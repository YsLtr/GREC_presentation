#!/usr/bin/env python3
"""Build the static GREC showcase index.html from the template and measured data."""
from __future__ import annotations

import html
import json
from collections import Counter
from pathlib import Path

from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import JsonLexer, PythonLexer

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "data" / "recommendations.json").read_text(encoding="utf-8"))
COVERS = json.loads((ROOT / "data" / "covers-manifest.json").read_text(encoding="utf-8"))
SCREENS = json.loads((ROOT / "data" / "screenshots-manifest.json").read_text(encoding="utf-8"))
TEMPLATE = (ROOT / "src" / "index.template.html").read_text(encoding="utf-8")

# Short interpretation of each measured sample. All numbers are derived from recommendations.json.
OBSERVATIONS = {
    "romance": "前 12 条结果都包含 Adventure 标签，其中 7 条包含 Casual 标签。排序第 1 的 ATRI -My Dear Moments- 混合相似度为 85.73%，最高相似度来自第 10 名 SeaBed，为 87.60%。",
    "horror": "前 12 条结果中有 10 条包含 Action 标签，9 条包含 Indie 标签。第 1 名 R.E.P.O. 的混合相似度为 92.00%，第 12 名 Among Us 为 68.05%。",
    "management": "前 12 条结果全部包含 Indie 标签，其中 10 条包含 Strategy 与 Simulation 标签。前 4 条相似度在 88.18% 至 92.78% 之间，第 5 条起降至 67.61% 至 68.30%。",
    "survival": "前 12 条结果中有 10 条包含 Indie 标签，9 条包含 Adventure 与 Action 标签。第 1 名 Sons Of The Forest 的混合相似度为 91.54%，第 12 名 Plains of Pain 为 89.40%。",
    "actionrpg": "前 12 条结果中有 9 条包含 Action 标签，8 条包含 RPG 标签。前 5 条相似度在 89.47% 至 91.10% 之间，第 6 条起降至 67.46% 至 68.44%。",
    "deckbuilder": "前 12 条结果中有 9 条包含 Strategy 标签，8 条包含 RPG 与 Indie 标签。第 1 名 9 Kings 的混合相似度为 90.30%，最高相似度来自第 10 名 The Royal Writ，为 91.05%。",
}

GALLERY = [
    ("romance", "desktop", "恋爱冒险结果页", "CLANNAD 70% + Senren＊Banka 30%，第 1 页 12 条"),
    ("horror", "desktop", "恐怖合作结果页", "Phasmophobia 70% + Lethal Company 30%"),
    ("management", "desktop", "经营模拟结果页", "Two Point Hospital 70% + Planet Coaster 30%"),
    ("survival", "desktop", "生存建造结果页", "Subnautica 60% + The Forest 40%"),
    ("mobile-results", "mobile", "移动端结果区", "推荐卡片在窄屏下按单列排列"),
    ("actionrpg", "desktop", "动作角色扮演结果页", "ELDEN RING 70% + Hollow Knight 30%"),
    ("search", "interaction", "搜索下拉状态", "输入 Hollow 后显示 10 条候选"),
    ("full-page", "interaction", "完整结果长页", "生存建造样本的第一页 12 张卡片"),
    ("mobile-top", "mobile", "移动端选择区", "搜索、已选游戏和权重滑块"),
    ("deckbuilder", "desktop", "卡牌策略结果页", "Slay the Spire 70% + Balatro 30%"),
]
GROUP_LABELS = {"desktop": "桌面结果", "mobile": "移动端", "interaction": "交互与长页"}


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def pygments_html(code: str, language: str) -> str:
    lexer = PythonLexer() if language == "python" else JsonLexer()
    rendered = highlight(code.strip(), lexer, HtmlFormatter(nowrap=True))
    return rendered.strip()


def percent(value: float) -> str:
    return f"{value * 100:.2f}%"


def int_percent(value: float) -> int:
    return int(round(value * 100))


def build_tabs() -> str:
    out = ['<div class="sample-tabs" role="tablist" aria-label="选择推荐样本类型">']
    for index, category in enumerate(DATA["categories"]):
        active = index == 0
        slug = category["slug"]
        out.append(
            f'<button class="sample-tab" type="button" role="tab" id="tab-{slug}" '
            f'aria-selected="{"true" if active else "false"}" aria-controls="panel-{slug}" '
            f'data-category="{slug}" tabindex="{"0" if active else "-1"}">'
            f'<span class="sample-tab-index">{index + 1:02d}</span>'
            f'<span class="sample-tab-label">{esc(category["label"])}</span>'
            f'</button>'
        )
    out.append("</div>")
    return "\n".join(out)


def top_result_html(rec: dict, details: dict) -> str:
    appid = rec["appid"]
    detail = details.get(str(appid), {})
    genres = " / ".join(rec.get("genres", [])[:3]) or "未标注"
    price = detail.get("price") or "暂无价格"
    label = detail.get("user_score_label") or "评价不足"
    title = esc(rec["name"])
    sim = percent(rec["similarity"])
    return (
        '<li class="top-result">'
        f'<span class="top-rank" aria-hidden="true">{rec["_rank"]:02d}</span>'
        '<div class="top-main">'
        f'<a class="top-name" href="https://store.steampowered.com/app/{appid}/" target="_blank" rel="noopener noreferrer">{title}</a>'
        f'<span class="top-meta">{esc(genres)}</span>'
        '</div>'
        '<div class="top-side">'
        f'<span class="top-similarity" title="混合相似度" aria-label="混合相似度 {sim}">{sim}</span>'
        f'<span class="top-detail">{esc(price)} · {esc(label)}</span>'
        '</div>'
        '</li>'
    )


def build_panel(category: dict, index: int) -> str:
    slug = category["slug"]
    label = category["label"]
    active = index == 0
    response = category["recommend"]["response"]
    recs = response["recommendations"]
    details = category["details"]["response"]["details"]
    inputs = sorted(category["inputs"], key=lambda x: -x["weight"])

    input_items = []
    for game in inputs:
        appid = game["appid"]
        cover = COVERS.get(str(appid), {})
        cover_path = cover.get("path", f"assets/img/games/{appid}.webp")
        input_items.append(
            '<li class="input-game">'
            f'<img class="input-cover" src="{esc(cover_path)}" alt="{esc(game["name"])} 的游戏封面" width="640" height="299" loading="lazy" decoding="async">'
            '<div class="input-meta">'
            f'<span class="input-name">{esc(game["name"])}</span>'
            f'<span class="input-appid">AppID {appid}</span>'
            '</div>'
            '<div class="input-weight">'
            f'<span class="weight-value">{int_percent(game["weight"])}%</span>'
            f'<span class="weight-track" aria-hidden="true"><i style="width:{int_percent(game["weight"])}%"></i></span>'
            '</div>'
            '</li>'
        )

    top_recs = []
    for rank, rec in enumerate(recs[:5], start=1):
        rec = dict(rec)
        rec["_rank"] = rank
        top_recs.append(top_result_html(rec, details))

    genre_counts = Counter(g for rec in recs for g in rec.get("genres", []))
    bars = []
    for genre, count in genre_counts.most_common(3):
        width = count / 12 * 100
        bars.append(
            '<div class="genre-bar">'
            f'<span class="genre-label" title="{esc(genre)}">{esc(genre)}</span>'
            f'<span class="genre-track" aria-hidden="true"><span class="genre-fill" style="width:{width:.2f}%"></span></span>'
            f'<span class="genre-count">{count}</span>'
            '</div>'
        )

    iframe = (
        f'<iframe class="embed-frame" src="embeds/{slug}.html" title="{esc(label)}推荐结果页面静态快照" loading="lazy"></iframe>'
        if active
        else f'<iframe class="embed-frame" data-src="embeds/{slug}.html" title="{esc(label)}推荐结果页面静态快照" loading="lazy"></iframe>'
    )

    summary = (
        '<div class="sample-summary">'
        '<article class="sample-card">'
        '<header class="sample-card-head"><h3>输入组合</h3><span class="sample-badge">2 个游戏</span></header>'
        '<ul class="input-games">' + "\n".join(input_items) + '</ul>'
        '<div class="input-rule"><span>内容通道 0.3</span><span>评论通道 0.7</span><span>Top 100</span></div>'
        '</article>'
        '<article class="sample-card">'
        f'<header class="sample-card-head"><h3>前 5 名结果</h3><span class="sample-badge">第 1 / {response["total_pages"]} 页 · 共 {response["total"]} 条</span></header>'
        '<p class="top-results-note">按综合分排序；百分比为混合相似度，名次还受评论数量影响。</p>'
        '<ol class="top-results">' + "\n".join(top_recs) + '</ol>'
        '</article>'
        '<article class="sample-card sample-observation">'
        '<header class="sample-card-head"><h3>本次观察</h3><span class="sample-badge">第 1 页 · 12 条</span></header>'
        f'<p class="obs-text">{esc(OBSERVATIONS[slug])}</p>'
        '<div class="genre-bars" role="group" aria-label="前 12 条结果的类型标签出现次数">' + "\n".join(bars) + '</div>'
        '<p class="obs-note">前 12 条结果均已补全价格与评价，完整列表见下方快照。</p>'
        '</article>'
        '</div>'
    )

    embed = (
        '<div class="embed-shell">'
        '<div class="embed-toolbar">'
        '<span class="embed-dots" aria-hidden="true"><i></i><i></i><i></i></span>'
        '<span class="embed-url">部署实例 · 第 1 页结果快照</span>'
        '<span class="embed-badge">静态快照</span>'
        f'<a class="embed-open" href="embeds/{slug}.html" target="_blank" rel="noopener noreferrer">独立打开 <svg class="icon" aria-hidden="true"><use href="#i-arrow-up-right"></use></svg></a>'
        '</div>'
        + iframe +
        '</div>'
        '<p class="embed-note">内嵌页面是 2026-12-18 的静态快照。搜索、按钮与滚动加载不会请求后端。独立页保留 12 条结果、价格与评价，可从卡片标题打开 Steam 商店。</p>'
    )

    hidden = "" if active else " hidden"
    return (
        f'<section class="sample-panel" id="panel-{slug}" role="tabpanel" aria-labelledby="tab-{slug}" data-category="{slug}" tabindex="0"{hidden}>'
        + summary + embed +
        '</section>'
    )


def build_samples() -> tuple[str, str]:
    tabs = build_tabs()
    panels = "\n".join(build_panel(category, index) for index, category in enumerate(DATA["categories"]))
    return tabs, panels


def build_gallery() -> str:
    screen_map = {item["slug"]: item for item in SCREENS["items"]}
    cards = []
    for slug, group, title, short in GALLERY:
        item = screen_map[slug]
        caption = item["caption"]
        alt = f"{title}：{short}。"
        cards.append(
            f'<figure class="shot-card" data-group="{group}">'
            f'<a class="shot-open" href="{item["full"]}" target="_blank" rel="noopener noreferrer" '
            f'data-full="{item["full"]}" data-title="{esc(title)}" data-caption="{esc(caption)}" '
            f'aria-haspopup="dialog" aria-label="放大查看：{esc(title)}">'
            f'<img src="{item["thumb"]}" alt="{esc(alt)}" width="{item["thumb_width"]}" height="{item["thumb_height"]}" loading="lazy" decoding="async">'
            '<span class="shot-zoom" aria-hidden="true"><svg class="icon" aria-hidden="true"><use href="#i-zoom"></use></svg></span>'
            '</a>'
            '<figcaption class="shot-caption">'
            f'<span class="shot-tag">{GROUP_LABELS[group]}</span>'
            f'<h3>{esc(title)}</h3>'
            f'<p>{esc(short)}</p>'
            '</figcaption>'
            '</figure>'
        )
    return "\n".join(cards)


def build_timing_chart() -> str:
    values = DATA["latency_ms"]["details"]
    categories = DATA["categories"]
    maximum = max(values)
    rows = []
    for category, value in zip(categories, values):
        width = value / maximum * 100
        rows.append(
            '<div class="bar-row">'
            f'<span class="bar-label">{esc(category["label"])}</span>'
            '<span class="bar-track" aria-hidden="true">'
            f'<span class="bar-fill" style="width:{width:.2f}%"></span>'
            '</span>'
            f'<span class="bar-value">{value:,.1f} ms</span>'
            '</div>'
        )
    return "\n".join(rows)


def build_code() -> dict[str, str]:
    load_code = '''app_embeddings_raw = np.fromfile(app_embeddings_path, dtype=np.float32)

if len(app_embeddings_raw) % expected_dim != 0:
    raise ValueError(
        f"Application embeddings data is not aligned with expected dimension {expected_dim}"
    )

num_vectors = len(app_embeddings_raw) // expected_dim
self.app_embeddings = app_embeddings_raw.reshape(num_vectors, expected_dim)
self._validate_embeddings(self.app_embeddings, "Application")

app_norms = np.linalg.norm(self.app_embeddings, axis=1)
app_is_normalized = np.allclose(app_norms, 1.0, atol=0.01)
if not app_is_normalized:
    self.app_embeddings = self.app_embeddings / app_norms[:, np.newaxis]'''

    fusion_code = '''# recommendation_system.py:430（融合；此处 review_weight 是评论通道权重）
rec['similarity'] = (game_weight * rec['content_similarity']) + (review_weight * rec['collaborative_similarity'])

# recommendation_system.py:267（重排；此处 review_weight 是评论数量权重）
final_score = base_score * (1 + REVIEW_COUNT_WEIGHT * review_weight + USER_SCORE_WEIGHT * user_score_weight)'''

    hnsw_code = '''if index_type == 'hnsw':
    # 构建 HNSW 索引，直接使用内积距离
    self.index = faiss.IndexHNSWFlat(self.dimension, 16, faiss.METRIC_INNER_PRODUCT)
    self.index.hnsw.efConstruction = 64
    self.index.hnsw.efSearch = 32
    self.index.add(self.vectors)'''

    steam_code = '''payload = {
    'ids': [{'appid': appid}],
    'context': {'language': language, 'country_code': country_code},
    'data_request': {
        'include_reviews': True,
        'include_all_purchase_options': True,
    },
}'''

    romance = DATA["categories"][0]
    request = {
        "games": [{"appid": game["appid"], "weight": game["weight"]} for game in romance["inputs"]],
        "page": 1,
        "per_page": 12,
    }
    response = romance["recommend"]["response"]
    first = response["recommendations"][0]
    response_excerpt = {
        "recommendations": [
            {
                "appid": first["appid"],
                "name": first["name"],
                "similarity": first["similarity"],
                "genres": first["genres"],
                "release_date": first["release_date"],
                "price": first["price"],
                "user_score_label": first["user_score_label"],
                "total_reviews": first["total_reviews"],
            }
        ],
        "total": response["total"],
        "page": response["page"],
        "per_page": response["per_page"],
        "total_pages": response["total_pages"],
    }

    return {
        "{{CODE_LOAD}}": pygments_html(load_code, "python"),
        "{{CODE_FUSION}}": pygments_html(fusion_code, "python"),
        "{{CODE_HNSW}}": pygments_html(hnsw_code, "python"),
        "{{CODE_STEAM}}": pygments_html(steam_code, "python"),
        "{{CODE_API_REQUEST}}": pygments_html(json.dumps(request, ensure_ascii=False, indent=2), "json"),
        "{{CODE_API_RESPONSE}}": pygments_html(json.dumps(response_excerpt, ensure_ascii=False, indent=2), "json"),
    }


def main() -> None:
    tabs, panels = build_samples()
    replacements = {
        "{{SAMPLES_TABS}}": tabs,
        "{{SAMPLES_PANELS}}": panels,
        "{{GALLERY_ITEMS}}": build_gallery(),
        "{{DETAIL_TIMING_CHART}}": build_timing_chart(),
    }
    replacements.update(build_code())

    output = TEMPLATE
    for key, value in replacements.items():
        output = output.replace(key, value)

    if "{{" in output and "}}" in output:
        leftovers = sorted(set(part for part in output.split("{{")[1:] if "}}" in part))
        raise SystemExit(f"Unreplaced placeholders remain: {leftovers}")

    (ROOT / "index.html").write_text(output, encoding="utf-8")
    print(f"Wrote {ROOT / 'index.html'} ({len(output):,} characters)")


if __name__ == "__main__":
    main()
