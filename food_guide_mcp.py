#!/usr/bin/env python3
'''
MCP Server for Travel Food Guide Data Management.

This server manages frequently-modified data (dishes, restaurants, provinces)
for the travel-food-guide website. Data is stored as JSON files in the data/ directory,
and the server provides tools to read, search, create, update, and delete records.

After data changes, use the `sync_to_js` tool to regenerate JS files for the website.
'''

import json
import os
import shutil
from typing import Optional, List, Dict, Any
from enum import Enum

from pydantic import BaseModel, Field, field_validator, ConfigDict
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp import Context

# ── Paths ──────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')
PROVINCE_FILE = os.path.join(DATA_DIR, 'province-data.json')
DISHES_FILE = os.path.join(DATA_DIR, 'city-dishes.json')
RESTAURANTS_FILE = os.path.join(DATA_DIR, 'city-restaurants.json')

JS_DIR = BASE_DIR  # JS files live alongside HTML

# ── Initialize MCP ──────────────────────────────────────────────────────────
mcp = FastMCP("food_guide_mcp")

# ── Data Loading Helpers ─────────────────────────────────────────────────────

def _load_json(filepath: str) -> dict:
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)


def _save_json(filepath: str, data: dict) -> None:
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _normalize_key(name: str) -> str:
    """Normalize a Chinese province/city name to a lowercase key."""
    mapping = {
        '四川': 'sichuan', '重庆': 'chongqing', '广东': 'guangdong',
        '广西': 'guangxi', '海南': 'hainan', '江苏': 'jiangsu',
        '浙江': 'zhejiang', '上海': 'shanghai', '山东': 'shandong',
        '湖南': 'hunan', '湖北': 'hubei', '福建': 'fujian',
        '安徽': 'anhui', '江西': 'jiangxi', '河南': 'henan',
        '河北': 'hebei', '北京': 'beijing', '天津': 'tianjin',
        '山西': 'shanxi', '陕西': 'shaanxi', '甘肃': 'gansu',
        '新疆': 'xinjiang', '宁夏': 'ningxia', '青海': 'qinghai',
        '黑龙江': 'heilongjiang', '吉林': 'jilin', '辽宁': 'liaoning',
        '内蒙古': 'neimenggu', '西藏': 'xizang', '贵州': 'guizhou',
        '云南': 'yunnan', '台湾': 'taiwan', '香港': 'xianggang',
        '澳门': 'aomen',
    }
    if name in mapping:
        return mapping[name]
    return name.lower().replace(' ', '').replace('_', '')


# ── Enums ───────────────────────────────────────────────────────────────────

class ResponseFormat(str, Enum):
    MARKDOWN = "markdown"
    JSON = "json"


# ── Pydantic Models ────────────────────────────────────────────────────────

class ProvinceInput(BaseModel):
    """Input for province-level queries."""
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    province: str = Field(..., description="省份名称或拼音key (e.g., '四川' or 'sichuan')", min_length=1)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN, description="输出格式")

    @field_validator('province')
    @classmethod
    def validate_province(cls, v: str) -> str:
        return _normalize_key(v.strip())


class CityInput(BaseModel):
    """Input for city-level queries."""
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    province: str = Field(..., description="省份名称或拼音key", min_length=1)
    city: str = Field(..., description="城市名称", min_length=1)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN, description="输出格式")

    @field_validator('province')
    @classmethod
    def validate_province(cls, v: str) -> str:
        return _normalize_key(v.strip())


class DishInput(BaseModel):
    """Input for dish-level queries."""
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    province: str = Field(..., description="省份名称或拼音key", min_length=1)
    city: str = Field(..., description="城市名称", min_length=1)
    dish_name: str = Field(..., description="菜品名称 (精确或模糊匹配)", min_length=1)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN, description="输出格式")

    @field_validator('province')
    @classmethod
    def validate_province(cls, v: str) -> str:
        return _normalize_key(v.strip())


class SearchInput(BaseModel):
    """Input for global search."""
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    keyword: str = Field(..., description="搜索关键词 (菜名/店名/城市)", min_length=1)
    search_type: str = Field(default='all', description="搜索范围: 'dish'(菜品), 'restaurant'(店铺), 'all'(全部)")
    limit: int = Field(default=20, description="最大返回数量", ge=1, le=100)
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN, description="输出格式")


class UpdateDishInput(BaseModel):
    """Input for updating a dish."""
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    province: str = Field(..., description="省份名称或拼音key", min_length=1)
    city: str = Field(..., description="城市名称", min_length=1)
    dish_name: str = Field(..., description="菜品名称 (精确匹配)", min_length=1)
    desc: Optional[str] = Field(default=None, description="菜品描述")
    heat: Optional[str] = Field(default=None, description="辣度星级 (e.g., '★★★★☆')")
    name: Optional[str] = Field(default=None, description="新菜品名称 (用于重命名)")

    @field_validator('province')
    @classmethod
    def validate_province(cls, v: str) -> str:
        return _normalize_key(v.strip())

    @field_validator('heat')
    @classmethod
    def validate_heat(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            valid = set('★☆')
            if not all(c in valid for c in v):
                raise ValueError("辣度只能包含 ★ 和 ☆ 字符")
        return v


class AddDishInput(BaseModel):
    """Input for adding a new dish."""
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    province: str = Field(..., description="省份名称或拼音key", min_length=1)
    city: str = Field(..., description="城市名称", min_length=1)
    dish_name: str = Field(..., description="菜品名称", min_length=1)
    desc: str = Field(..., description="菜品描述", min_length=1)
    heat: str = Field(default='☆☆☆☆☆', description="辣度星级")

    @field_validator('province')
    @classmethod
    def validate_province(cls, v: str) -> str:
        return _normalize_key(v.strip())

    @field_validator('heat')
    @classmethod
    def validate_heat(cls, v: str) -> str:
        valid = set('★☆')
        if not all(c in valid for c in v):
            raise ValueError("辣度只能包含 ★ 和 ☆ 字符")
        return v


class DeleteDishInput(BaseModel):
    """Input for deleting a dish."""
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    province: str = Field(..., description="省份名称或拼音key", min_length=1)
    city: str = Field(..., description="城市名称", min_length=1)
    dish_name: str = Field(..., description="菜品名称 (精确匹配)", min_length=1)

    @field_validator('province')
    @classmethod
    def validate_province(cls, v: str) -> str:
        return _normalize_key(v.strip())


class UpdateRestaurantInput(BaseModel):
    """Input for updating a restaurant."""
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    province: str = Field(..., description="省份名称或拼音key", min_length=1)
    city: str = Field(..., description="城市名称", min_length=1)
    restaurant_name: str = Field(..., description="店铺名称 (精确匹配)", min_length=1)
    tag: Optional[str] = Field(default=None, description="标签 (e.g., '老字号', '网红', '米其林')")
    desc: Optional[str] = Field(default=None, description="店铺描述")
    rating: Optional[str] = Field(default=None, description="评分 (e.g., '4.8')")
    name: Optional[str] = Field(default=None, description="新店铺名称 (用于重命名)")

    @field_validator('province')
    @classmethod
    def validate_province(cls, v: str) -> str:
        return _normalize_key(v.strip())


class AddRestaurantInput(BaseModel):
    """Input for adding a new restaurant."""
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    province: str = Field(..., description="省份名称或拼音key", min_length=1)
    city: str = Field(..., description="城市名称", min_length=1)
    restaurant_name: str = Field(..., description="店铺名称", min_length=1)
    tag: str = Field(default='地方名店', description="标签")
    desc: str = Field(default='', description="店铺描述")
    rating: str = Field(default='4.5', description="评分")

    @field_validator('province')
    @classmethod
    def validate_province(cls, v: str) -> str:
        return _normalize_key(v.strip())


class DeleteRestaurantInput(BaseModel):
    """Input for deleting a restaurant."""
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    province: str = Field(..., description="省份名称或拼音key", min_length=1)
    city: str = Field(..., description="城市名称", min_length=1)
    restaurant_name: str = Field(..., description="店铺名称 (精确匹配)", min_length=1)

    @field_validator('province')
    @classmethod
    def validate_province(cls, v: str) -> str:
        return _normalize_key(v.strip())


class AddCityInput(BaseModel):
    """Input for adding a new city to a province."""
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    province: str = Field(..., description="省份名称或拼音key", min_length=1)
    city: str = Field(..., description="城市名称", min_length=1)

    @field_validator('province')
    @classmethod
    def validate_province(cls, v: str) -> str:
        return _normalize_key(v.strip())


class SyncInput(BaseModel):
    """Input for syncing JSON data to JS files."""
    model_config = ConfigDict(str_strip_whitespace=True, extra='forbid')
    files: List[str] = Field(
        default=['province-data', 'city-dishes', 'city-restaurants'],
        description="要同步的文件列表，可选: 'province-data', 'city-dishes', 'city-restaurants'"
    )


# ── Helper: Re-number dishes after add/delete ────────────────────────────────

def _renumber_dishes(dishes: list) -> list:
    """Renumber dish num fields after modification."""
    for i, d in enumerate(dishes):
        d['num'] = f'{i + 1:02d}'
    return dishes


# ── Helper: Get province display name ──────────────────────────────────────

def _province_name(prov_key: str) -> str:
    """Get Chinese province name from key."""
    data = _load_json(PROVINCE_FILE)
    if prov_key in data and 'name' in data[prov_key]:
        return data[prov_key]['name']
    return prov_key


# ── Helper: Format dish as markdown ──────────────────────────────────────────

def _fmt_dish_md(d: dict, city_name: str, idx: int) -> str:
    return f"**{idx}. {d['name']}** ({city_name})\n  - 描述: {d.get('desc', '')}\n  - 辣度: {d.get('heat', '')}"


def _fmt_rest_md(r: dict, city_name: str, idx: int) -> str:
    return f"**{idx}. {r['name']}** ({city_name})\n  - 标签: {r.get('tag', '')}\n  - 描述: {r.get('desc', '')}\n  - 评分: {r.get('rating', '')}"


# ═══════════════════════════════════════════════════════════════════════════════
# TOOLS: Read Operations (read-only)
# ═══════════════════════════════════════════════════════════════════════════════

@mcp.tool(
    name="food_list_provinces",
    annotations={"title": "列出所有省份", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
async def food_list_provinces(params: ProvinceInput) -> str:
    '''列出所有省份及其基本信息。

    Args:
        params (ProvinceInput): 省份参数（province字段会被忽略，用于兼容）

    Returns:
        所有省份列表，包含名称、拼音key、标题、标签等信息
    '''
    data = _load_json(PROVINCE_FILE)

    if params.response_format == ResponseFormat.JSON:
        result = {}
        for key, val in data.items():
            result[key] = {
                'name': val.get('name', ''),
                'en': val.get('en', ''),
                'title': val.get('title', ''),
                'tag': val.get('tag', ''),
                'dish_count': len(val.get('dishes', []))
            }
        return json.dumps(result, ensure_ascii=False, indent=2)

    lines = ['# 省份列表', '', f'共 {len(data)} 个省份\n']
    for key, val in data.items():
        dish_names = [d['name'] for d in val.get('dishes', [])]
        lines.append(f"## {val.get('name', key)} ({val.get('en', key)})")
        lines.append(f"- **拼音key**: `{key}`")
        lines.append(f"- **标题**: {val.get('title', '')}")
        lines.append(f"- **代表菜**: {', '.join(dish_names)}")
        lines.append('')
    return '\n'.join(lines)


@mcp.tool(
    name="food_list_cities",
    annotations={"title": "列出省份下所有城市", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
async def food_list_cities(params: ProvinceInput) -> str:
    '''列出指定省份下的所有城市及其菜品/店铺数量。

    Args:
        params (ProvinceInput): 包含province (省份名称或拼音key)

    Returns:
        该省下所有城市的列表，含菜品数和店铺数
    '''
    dishes_data = _load_json(DISHES_FILE)
    rests_data = _load_json(RESTAURANTS_FILE)

    prov_name = _province_name(params.province)
    dishes_cities = dishes_data.get(params.province, {})
    rests_cities = rests_data.get(params.province, {})

    if not dishes_cities:
        return f"错误: 未找到省份 '{params.province}' ({prov_name}) 的数据"

    if params.response_format == ResponseFormat.JSON:
        result = []
        for city_name in dishes_cities:
            result.append({
                'city': city_name,
                'dish_count': len(dishes_cities.get(city_name, [])),
                'restaurant_count': len(rests_cities.get(city_name, []))
            })
        return json.dumps({'province': prov_name, 'cities': result}, ensure_ascii=False, indent=2)

    lines = [f'# {prov_name} - 城市列表', '', f'共 {len(dishes_cities)} 个城市\n']
    for city_name in dishes_cities:
        dc = len(dishes_cities.get(city_name, []))
        rc = len(rests_cities.get(city_name, []))
        lines.append(f"**{city_name}** - {dc} 道菜品, {rc} 家店铺")
    return '\n'.join(lines)


@mcp.tool(
    name="food_get_dishes",
    annotations={"title": "获取城市菜品列表", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
async def food_get_dishes(params: CityInput) -> str:
    '''获取指定省份城市下的所有菜品。

    Args:
        params (CityInput): 包含province (省份), city (城市名)

    Returns:
        该城市的菜品列表，含名称、描述、辣度
    '''
    data = _load_json(DISHES_FILE)
    prov_name = _province_name(params.province)

    cities = data.get(params.province, {})
    if not cities:
        return f"错误: 未找到省份 '{params.province}' ({prov_name})"
    dishes = cities.get(params.city)
    if dishes is None:
        available = list(cities.keys())
        return f"错误: 未找到城市 '{params.city}'。可用城市: {', '.join(available[:20])}"

    if params.response_format == ResponseFormat.JSON:
        return json.dumps({'province': prov_name, 'city': params.city, 'dishes': dishes}, ensure_ascii=False, indent=2)

    lines = [f'# {prov_name} · {params.city} - 菜品', '', f'共 {len(dishes)} 道菜品\n']
    for i, d in enumerate(dishes, 1):
        lines.append(f"{i}. **{d['name']}** - {d.get('desc', '')} (辣度: {d.get('heat', '')})")
    return '\n'.join(lines)


@mcp.tool(
    name="food_get_restaurants",
    annotations={"title": "获取城市店铺列表", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
async def food_get_restaurants(params: CityInput) -> str:
    '''获取指定省份城市下的所有店铺。

    Args:
        params (CityInput): 包含province (省份), city (城市名)

    Returns:
        该城市的店铺列表，含名称、标签、描述、评分
    '''
    data = _load_json(RESTAURANTS_FILE)
    prov_name = _province_name(params.province)

    cities = data.get(params.province, {})
    if not cities:
        return f"错误: 未找到省份 '{params.province}' ({prov_name})"
    rests = cities.get(params.city)
    if rests is None:
        available = list(cities.keys())
        return f"错误: 未找到城市 '{params.city}'。可用城市: {', '.join(available[:20])}"

    if params.response_format == ResponseFormat.JSON:
        return json.dumps({'province': prov_name, 'city': params.city, 'restaurants': rests}, ensure_ascii=False, indent=2)

    lines = [f'# {prov_name} · {params.city} - 店铺', '', f'共 {len(rests)} 家店铺\n']
    for i, r in enumerate(rests, 1):
        lines.append(f"{i}. **{r['name']}** [{r.get('tag', '')}] - {r.get('desc', '')} (评分: {r.get('rating', '')})")
    return '\n'.join(lines)


@mcp.tool(
    name="food_search",
    annotations={"title": "搜索菜品或店铺", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
async def food_search(params: SearchInput) -> str:
    '''全局搜索菜品或店铺。

    Args:
        params (SearchInput): 包含keyword (关键词), search_type ('dish'/'restaurant'/'all'), limit

    Returns:
        匹配的菜品和/或店铺列表
    '''
    keyword = params.keyword.lower()
    results = []
    count = 0

    if params.search_type in ('dish', 'all'):
        dishes_data = _load_json(DISHES_FILE)
        for prov_key, prov_cities in dishes_data.items():
            prov_name = _province_name(prov_key)
            for city_name, dishes in prov_cities.items():
                for d in dishes:
                    if keyword in d.get('name', '').lower() or keyword in d.get('desc', '').lower():
                        results.append({'type': '菜品', 'province': prov_name, 'city': city_name, 'name': d['name'], 'desc': d.get('desc', ''), 'heat': d.get('heat', '')})
                        count += 1
                        if count >= params.limit:
                            break
                if count >= params.limit:
                    break
            if count >= params.limit:
                break

    if params.search_type in ('restaurant', 'all') and count < params.limit:
        rests_data = _load_json(RESTAURANTS_FILE)
        for prov_key, prov_cities in rests_data.items():
            prov_name = _province_name(prov_key)
            for city_name, rests in prov_cities.items():
                for r in rests:
                    if keyword in r.get('name', '').lower() or keyword in r.get('desc', '').lower():
                        results.append({'type': '店铺', 'province': prov_name, 'city': city_name, 'name': r['name'], 'tag': r.get('tag', ''), 'desc': r.get('desc', ''), 'rating': r.get('rating', '')})
                        count += 1
                        if count >= params.limit:
                            break
                if count >= params.limit:
                    break
            if count >= params.limit:
                break

    if not results:
        return f"未找到与 '{params.keyword}' 相关的结果"

    if params.response_format == ResponseFormat.JSON:
        return json.dumps({'keyword': params.keyword, 'total': len(results), 'results': results}, ensure_ascii=False, indent=2)

    lines = [f'# 搜索结果: "{params.keyword}"', '', f'找到 {len(results)} 条结果\n']
    for r in results:
        lines.append(f"- **[{r['type']}] {r['name']}** ({r['province']} · {r['city']}) - {r['desc']}")
    return '\n'.join(lines)


# ═══════════════════════════════════════════════════════════════════════════════
# TOOLS: Write Operations (data modification)
# ═══════════════════════════════════════════════════════════════════════════════

@mcp.tool(
    name="food_update_dish",
    annotations={"title": "更新菜品信息", "readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
async def food_update_dish(params: UpdateDishInput) -> str:
    '''更新指定城市的菜品信息。支持修改描述、辣度和名称。

    Args:
        params (UpdateDishInput): 包含province, city, dish_name, 以及要修改的字段(desc/heat/name)

    Returns:
        更新后的菜品信息
    '''
    data = _load_json(DISHES_FILE)
    prov_name = _province_name(params.province)

    cities = data.get(params.province, {})
    dishes = cities.get(params.city)
    if dishes is None:
        return f"错误: 未找到 {prov_name} · {params.city}"

    found = None
    for d in dishes:
        if d.get('name') == params.dish_name:
            found = d
            break

    if found is None:
        available = [d['name'] for d in dishes]
        return f"错误: 未找到菜品 '{params.dish_name}'。该城市菜品: {', '.join(available)}"

    changes = []
    if params.desc is not None:
        found['desc'] = params.desc
        changes.append('描述')
    if params.heat is not None:
        found['heat'] = params.heat
        changes.append('辣度')
    if params.name is not None:
        old_name = found['name']
        found['name'] = params.name
        changes.append(f'名称: {old_name} -> {params.name}')

    _save_json(DISHES_FILE, data)

    result = f"已更新菜品 **{params.dish_name}** ({prov_name} · {params.city})，修改了: {', '.join(changes)}"
    result += f"\n\n当前: {found['name']} - {found.get('desc', '')} (辣度: {found.get('heat', '')})"
    result += "\n\n提示: 修改完成后请使用 `food_sync_to_js` 同步到网站JS文件。"
    return result


@mcp.tool(
    name="food_add_dish",
    annotations={"title": "添加新菜品", "readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False}
)
async def food_add_dish(params: AddDishInput) -> str:
    '''向指定城市添加新菜品。

    Args:
        params (AddDishInput): 包含province, city, dish_name, desc, heat

    Returns:
        添加结果
    '''
    data = _load_json(DISHES_FILE)
    prov_name = _province_name(params.province)

    if params.province not in data:
        data[params.province] = {}
    if params.city not in data[params.province]:
        data[params.province][params.city] = []

    dishes = data[params.province][params.city]

    # Check duplicate
    for d in dishes:
        if d.get('name') == params.dish_name:
            return f"错误: 菜品 '{params.dish_name}' 已存在于 {prov_name} · {params.city}"

    new_dish = {
        'num': f'{len(dishes) + 1:02d}',
        'name': params.dish_name,
        'desc': params.desc,
        'heat': params.heat
    }
    dishes.append(new_dish)
    _save_json(DISHES_FILE, data)

    return f"已添加菜品 **{params.dish_name}** 到 {prov_name} · {params.city}\n描述: {params.desc}\n辣度: {params.heat}\n\n提示: 修改完成后请使用 `food_sync_to_js` 同步到网站JS文件。"


@mcp.tool(
    name="food_delete_dish",
    annotations={"title": "删除菜品", "readOnlyHint": False, "destructiveHint": True, "idempotentHint": True, "openWorldHint": False}
)
async def food_delete_dish(params: DeleteDishInput) -> str:
    '''删除指定城市的菜品。

    Args:
        params (DeleteDishInput): 包含province, city, dish_name

    Returns:
        删除结果
    '''
    data = _load_json(DISHES_FILE)
    prov_name = _province_name(params.province)

    cities = data.get(params.province, {})
    dishes = cities.get(params.city, [])

    idx = None
    for i, d in enumerate(dishes):
        if d.get('name') == params.dish_name:
            idx = i
            break

    if idx is None:
        return f"错误: 未找到菜品 '{params.dish_name}'"

    removed = dishes.pop(idx)
    dishes = _renumber_dishes(dishes)
    data[params.province][params.city] = dishes
    _save_json(DISHES_FILE, data)

    return f"已删除菜品 **{removed['name']}** ({prov_name} · {params.city})\n剩余 {len(dishes)} 道菜品。\n\n提示: 修改完成后请使用 `food_sync_to_js` 同步到网站JS文件。"


@mcp.tool(
    name="food_update_restaurant",
    annotations={"title": "更新店铺信息", "readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
async def food_update_restaurant(params: UpdateRestaurantInput) -> str:
    '''更新指定城市的店铺信息。支持修改标签、描述、评分和名称。

    Args:
        params (UpdateRestaurantInput): 包含province, city, restaurant_name, 以及要修改的字段(tag/desc/rating/name)

    Returns:
        更新后的店铺信息
    '''
    data = _load_json(RESTAURANTS_FILE)
    prov_name = _province_name(params.province)

    cities = data.get(params.province, {})
    rests = cities.get(params.city)
    if rests is None:
        return f"错误: 未找到 {prov_name} · {params.city}"

    found = None
    for r in rests:
        if r.get('name') == params.restaurant_name:
            found = r
            break

    if found is None:
        available = [r['name'] for r in rests]
        return f"错误: 未找到店铺 '{params.restaurant_name}'。该城市店铺: {', '.join(available)}"

    changes = []
    if params.tag is not None:
        found['tag'] = params.tag
        changes.append('标签')
    if params.desc is not None:
        found['desc'] = params.desc
        changes.append('描述')
    if params.rating is not None:
        found['rating'] = params.rating
        changes.append('评分')
    if params.name is not None:
        old_name = found['name']
        found['name'] = params.name
        changes.append(f'名称: {old_name} -> {params.name}')

    _save_json(RESTAURANTS_FILE, data)

    result = f"已更新店铺 **{params.restaurant_name}** ({prov_name} · {params.city})，修改了: {', '.join(changes)}"
    result += f"\n\n当前: {found['name']} [{found.get('tag', '')}] - {found.get('desc', '')} (评分: {found.get('rating', '')})"
    result += "\n\n提示: 修改完成后请使用 `food_sync_to_js` 同步到网站JS文件。"
    return result


@mcp.tool(
    name="food_add_restaurant",
    annotations={"title": "添加新店铺", "readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False}
)
async def food_add_restaurant(params: AddRestaurantInput) -> str:
    '''向指定城市添加新店铺。

    Args:
        params (AddRestaurantInput): 包含province, city, restaurant_name, tag, desc, rating

    Returns:
        添加结果
    '''
    data = _load_json(RESTAURANTS_FILE)
    prov_name = _province_name(params.province)

    if params.province not in data:
        data[params.province] = {}
    if params.city not in data[params.province]:
        data[params.province][params.city] = []

    rests = data[params.province][params.city]

    for r in rests:
        if r.get('name') == params.restaurant_name:
            return f"错误: 店铺 '{params.restaurant_name}' 已存在于 {prov_name} · {params.city}"

    new_rest = {
        'name': params.restaurant_name,
        'tag': params.tag,
        'desc': params.desc,
        'rating': params.rating
    }
    rests.append(new_rest)
    _save_json(RESTAURANTS_FILE, data)

    return f"已添加店铺 **{params.restaurant_name}** 到 {prov_name} · {params.city}\n标签: {params.tag}\n描述: {params.desc}\n评分: {params.rating}\n\n提示: 修改完成后请使用 `food_sync_to_js` 同步到网站JS文件。"


@mcp.tool(
    name="food_delete_restaurant",
    annotations={"title": "删除店铺", "readOnlyHint": False, "destructiveHint": True, "idempotentHint": True, "openWorldHint": False}
)
async def food_delete_restaurant(params: DeleteRestaurantInput) -> str:
    '''删除指定城市的店铺。

    Args:
        params (DeleteRestaurantInput): 包含province, city, restaurant_name

    Returns:
        删除结果
    '''
    data = _load_json(RESTAURANTS_FILE)
    prov_name = _province_name(params.province)

    cities = data.get(params.province, {})
    rests = cities.get(params.city, [])

    idx = None
    for i, r in enumerate(rests):
        if r.get('name') == params.restaurant_name:
            idx = i
            break

    if idx is None:
        return f"错误: 未找到店铺 '{params.restaurant_name}'"

    removed = rests.pop(idx)
    _save_json(RESTAURANTS_FILE, data)

    return f"已删除店铺 **{removed['name']}** ({prov_name} · {params.city})\n剩余 {len(rests)} 家店铺。\n\n提示: 修改完成后请使用 `food_sync_to_js` 同步到网站JS文件。"


@mcp.tool(
    name="food_add_city",
    annotations={"title": "添加新城市", "readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": False}
)
async def food_add_city(params: AddCityInput) -> str:
    '''向指定省份添加新城市（空城市，后续可添加菜品和店铺）。

    Args:
        params (AddCityInput): 包含province, city

    Returns:
        添加结果
    '''
    dish_data = _load_json(DISHES_FILE)
    rest_data = _load_json(RESTAURANTS_FILE)
    prov_name = _province_name(params.province)

    added = []
    if params.city not in dish_data.get(params.province, {}):
        if params.province not in dish_data:
            dish_data[params.province] = {}
        dish_data[params.province][params.city] = []
        _save_json(DISHES_FILE, dish_data)
        added.append('菜品数据')

    if params.city not in rest_data.get(params.province, {}):
        if params.province not in rest_data:
            rest_data[params.province] = {}
        rest_data[params.province][params.city] = []
        _save_json(RESTAURANTS_FILE, rest_data)
        added.append('店铺数据')

    if not added:
        return f"城市 '{params.city}' 已存在于 {prov_name}"

    return f"已添加城市 **{params.city}** 到 {prov_name} ({', '.join(added)})\n\n提示: 可使用 food_add_dish / food_add_restaurant 向该城市添加数据。"


# ═══════════════════════════════════════════════════════════════════════════════
# TOOL: Sync JSON -> JS
# ═══════════════════════════════════════════════════════════════════════════════

@mcp.tool(
    name="food_sync_to_js",
    annotations={"title": "同步JSON数据到网站JS文件", "readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
async def food_sync_to_js(params: SyncInput) -> str:
    '''将 JSON 数据文件同步转换为网站使用的 JS 文件。

    修改 JSON 数据后，必须调用此工具才能让网站生效。
    会将 data/*.json 转换为根目录下的 *.js 文件。

    Args:
        params (SyncInput): files 指定要同步的文件，默认全部

    Returns:
        同步结果
    '''
    results = []

    file_map = {
        'province-data': (PROVINCE_FILE, 'PROVINCE_DATA', os.path.join(JS_DIR, 'province-data.js')),
        'city-dishes': (DISHES_FILE, 'CITY_DISHES', os.path.join(JS_DIR, 'city-dishes.js')),
        'city-restaurants': (RESTAURANTS_FILE, 'CITY_RESTAURANTS', os.path.join(JS_DIR, 'city-restaurants.js')),
    }

    for fname in params.files:
        if fname not in file_map:
            results.append(f"- {fname}: 未知文件名，跳过")
            continue

        json_path, var_name, js_path = file_map[fname]
        if not os.path.exists(json_path):
            results.append(f"- {fname}: JSON源文件不存在，跳过")
            continue

        data = _load_json(json_path)
        js_content = f'var {var_name} = {json.dumps(data, ensure_ascii=False, indent=2)};\n'
        with open(js_path, 'w', encoding='utf-8') as f:
            f.write(js_content)

        size_kb = os.path.getsize(js_path) / 1024
        results.append(f"- {fname}.js -> {size_kb:.1f} KB")

    summary = f"已同步 {len(params.files)} 个文件到JS格式:\n" + '\n'.join(results)
    summary += "\n\n网站现在可以使用最新的数据了。刷新页面即可看到变化。"
    return summary


# ═══════════════════════════════════════════════════════════════════════════════
# TOOL: Get stats
# ═══════════════════════════════════════════════════════════════════════════════

@mcp.tool(
    name="food_get_stats",
    annotations={"title": "获取数据统计", "readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}
)
async def food_get_stats() -> str:
    '''获取美食数据总览统计。

    Returns:
        省份数、城市数、菜品数、店铺数等统计信息
    '''
    prov_data = _load_json(PROVINCE_FILE)
    dish_data = _load_json(DISHES_FILE)
    rest_data = _load_json(RESTAURANTS_FILE)

    prov_count = len(prov_data)
    city_count = sum(len(v) for v in dish_data.values())
    dish_count = sum(len(dishes) for prov in dish_data.values() for dishes in prov.values())
    rest_count = sum(len(rests) for prov in rest_data.values() for rests in prov.values())

    return json.dumps({
        'provinces': prov_count,
        'cities': city_count,
        'dishes': dish_count,
        'restaurants': rest_count,
        'data_files': {
            'province-data.json': f"{os.path.getsize(PROVINCE_FILE)/1024:.1f} KB",
            'city-dishes.json': f"{os.path.getsize(DISHES_FILE)/1024:.1f} KB",
            'city-restaurants.json': f"{os.path.getsize(RESTAURANTS_FILE)/1024:.1f} KB"
        }
    }, ensure_ascii=False, indent=2)


# ═══════════════════════════════════════════════════════════════════════════════
# RESOURCES: Expose data as MCP resources
# ═══════════════════════════════════════════════════════════════════════════════

@mcp.resource("food://provinces")
async def resource_provinces() -> str:
    """All province data as JSON."""
    with open(PROVINCE_FILE, 'r', encoding='utf-8') as f:
        return f.read()

@mcp.resource("food://dishes")
async def resource_dishes() -> str:
    """All city dishes data as JSON."""
    with open(DISHES_FILE, 'r', encoding='utf-8') as f:
        return f.read()

@mcp.resource("food://restaurants")
async def resource_restaurants() -> str:
    """All city restaurants data as JSON."""
    with open(RESTAURANTS_FILE, 'r', encoding='utf-8') as f:
        return f.read()


# ═══════════════════════════════════════════════════════════════════════════════
# Entry Point
# ═══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    mcp.run()
