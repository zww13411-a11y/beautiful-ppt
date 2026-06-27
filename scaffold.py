#!/usr/bin/env python3
"""
beautiful-ppt scaffold — Markdown → 16:9 HTML 翻页演示

用法:
  python scaffold.py input.md -o output.html --theme dark-business

从 Markdown 读取内容，按切页规则分割，应用主题模板，生成单文件 HTML。
"""

import argparse
import json
import os
import re
import sys

# ── 主题定义 ────────────────────────────────────────────────────────

THEMES = {}

THEMES["dark-business"] = {
    "name": "深色商务",
    "css": """
:root {
  --be-clr-bg-page: #0d1117;
  --be-clr-bg-surface: #161b22;
  --be-clr-bg-elevated: #1c2333;
  --be-clr-bg-accent: #cf0a2c;
  --be-clr-text-primary: #f0f6fc;
  --be-clr-text-secondary: #8b949e;
  --be-clr-text-tertiary: #6e7681;
  --be-clr-text-on-accent: #ffffff;
  --be-clr-accent: #cf0a2c;
  --be-clr-accent-subtle: rgba(207, 10, 44, 0.15);
  --be-clr-border: #30363d;
  --be-clr-border-light: #21262d;
  --be-clr-divider: #30363d;
  --be-clr-chart-1: #cf0a2c;
  --be-clr-chart-2: #d4a843;
  --be-clr-chart-3: #58a6ff;
  --be-clr-chart-4: #3fb950;
  --be-clr-chart-neg: #f85149;
  --be-clr-chart-pos: #3fb950;
  --be-clr-chart-grid: #30363d;
  --be-font-display: 'Inter', 'Noto Sans SC', -apple-system, sans-serif;
  --be-font-body: 'Inter', 'Noto Sans SC', -apple-system, sans-serif;
  --be-font-mono: 'JetBrains Mono', 'SF Mono', monospace;
  --be-fs-hero: 56px;
  --be-fs-h1: 40px;
  --be-fs-h2: 32px;
  --be-fs-h3: 24px;
  --be-fs-body: 18px;
  --be-fs-small: 14px;
  --be-fs-caption: 12px;
  --be-sp-page: 64px;
  --be-sp-card: 32px;
  --be-sp-gap: 24px;
  --be-shd-card: 0 4px 12px rgba(0,0,0,0.3);
  --be-shd-elevated: 0 8px 24px rgba(0,0,0,0.5);
  --be-anm-duration: 0.4s;
  --be-anm-easing: cubic-bezier(0.4, 0, 0.2, 1);
}
"""
}

THEMES["light-corp"] = {
    "name": "白底稳重",
    "css": """
:root {
  --be-clr-bg-page: #ffffff;
  --be-clr-bg-surface: #f5f6f8;
  --be-clr-bg-elevated: #ebedf0;
  --be-clr-bg-accent: #1a3a6b;
  --be-clr-text-primary: #1a1a2e;
  --be-clr-text-secondary: #6b7280;
  --be-clr-text-tertiary: #9ca3af;
  --be-clr-text-on-accent: #ffffff;
  --be-clr-accent: #1a3a6b;
  --be-clr-accent-subtle: rgba(26, 58, 107, 0.08);
  --be-clr-border: #e5e7eb;
  --be-clr-border-light: #f3f4f6;
  --be-clr-divider: #e5e7eb;
  --be-clr-chart-1: #1a3a6b;
  --be-clr-chart-2: #cf0a2c;
  --be-clr-chart-3: #2563eb;
  --be-clr-chart-4: #059669;
  --be-clr-chart-neg: #dc2626;
  --be-clr-chart-pos: #16a34a;
  --be-clr-chart-grid: #e5e7eb;
  --be-font-display: 'Noto Sans SC', 'Inter', -apple-system, sans-serif;
  --be-font-body: 'Noto Sans SC', 'Inter', -apple-system, sans-serif;
  --be-font-mono: 'JetBrains Mono', 'SF Mono', monospace;
  --be-fs-hero: 52px;
  --be-fs-h1: 36px;
  --be-fs-h2: 28px;
  --be-fs-h3: 22px;
  --be-fs-body: 16px;
  --be-fs-small: 13px;
  --be-fs-caption: 11px;
  --be-sp-page: 56px;
  --be-sp-card: 28px;
  --be-sp-gap: 20px;
  --be-shd-card: 0 1px 3px rgba(0,0,0,0.1);
  --be-shd-elevated: 0 4px 12px rgba(0,0,0,0.08);
  --be-anm-duration: 0.35s;
  --be-anm-easing: cubic-bezier(0.4, 0, 0.2, 1);
}
"""
}


# ── Markdown 解析 ────────────────────────────────────────────────────

def parse_chart_block(lines, start):
    """Parse a :::chart block. Returns (chart_config, end_line_index)."""
    config = {"type": "bar", "data": [], "label": [], "title": "",
              "color": None, "showValue": True, "legend": True,
              "width": "100%", "height": "400px"}
    i = start
    # first line: :::chart <type> [extra params...]
    header = lines[i].strip()
    parts = header.split()
    if len(parts) >= 2:
        config["type"] = parts[1].lower()
    # parse extra params from header
    for p in parts[2:]:
        if "=" in p:
            k, v = p.split("=", 1)
            k = k.strip().lower()
            v = _parse_chart_value(v)
            config[k] = v
    i += 1
    # read lines until ::: or end
    while i < len(lines):
        line = lines[i].strip()
        if line == ":::":
            break
        # key=value pairs
        if "=" in line and not line.startswith("---"):
            k, v = line.split("=", 1)
            k = k.strip().lower()
            v = _parse_chart_value(v.strip())
            config[k] = v
        elif line.startswith("title="):
            config["title"] = line[6:].strip().strip("\"'")
        i += 1
    return config, i + 1


def _parse_chart_value(val):
    """Parse a chart parameter value."""
    val = val.strip()
    # try JSON array
    if val.startswith("[") and val.endswith("]"):
        try:
            return json.loads(val)
        except json.JSONDecodeError:
            # could be a string array with quotes
            inner = val[1:-1].strip()
            if "," in inner:
                return [x.strip().strip("'\"") for x in inner.split(",")]
            return [inner.strip().strip("'\"")]
    # try number
    try:
        if "." in val:
            return float(val)
        return int(val)
    except ValueError:
        pass
    # boolean
    if val.lower() in ("true", "yes"):
        return True
    if val.lower() in ("false", "no"):
        return False
    # string
    return val.strip("\"'")


def parse_markdown(text):
    """
    Parse markdown into slides.
    Returns list of dicts: {type, title, content_lines, charts, is_title_slide}
    """
    lines = text.split("\n")
    slides = []
    current_slide = None
    pending_type = None  # type set by <!-- slide type=X -->, absorbed by next heading

    def ensure_slide():
        nonlocal current_slide
        if current_slide is None:
            current_slide = {
                "type": "normal",
                "title": "",
                "content_lines": [],
                "charts": [],
                "is_title_slide": False,
            }
        return current_slide

    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # ── Force new slide ──
        if stripped == "<!-- new slide -->":
            if current_slide is not None:
                slides.append(current_slide)
            current_slide = None
            i += 1
            continue

        # ── Slide type declaration ──
        # Sets pending type to be absorbed by next heading, or creates content slide
        m = re.match(r"<!--\s*slide\s+type=(\w+)\s*-->", stripped)
        if m:
            slide_type = m.group(1)
            if current_slide is not None and (current_slide["content_lines"] or current_slide["charts"]):
                slides.append(current_slide)
                current_slide = None
            # Set pending type — next heading will absorb it
            pending_type = slide_type
            i += 1
            continue

        # ── Chart block ──
        if stripped.startswith(":::chart"):
            ensure_slide()
            chart_config, end_i = parse_chart_block(lines, i)
            current_slide["charts"].append(chart_config)
            i = end_i
            continue

        # ── H1 → title slide ──
        m = re.match(r"^#\s+(.+)$", stripped)
        if m:
            ensure_slide()
            # If current slide has content, it becomes previous; this starts new
            if current_slide["content_lines"] or current_slide["charts"]:
                slides.append(current_slide)
                current_slide = None
                ensure_slide()
            current_slide["title"] = m.group(1)
            current_slide["type"] = pending_type or "title"
            current_slide["is_title_slide"] = True
            pending_type = None
            i += 1
            continue

        # ── H2 → new slide ──
        m = re.match(r"^##\s+(.+)$", stripped)
        if m:
            if current_slide is not None:
                slides.append(current_slide)
            current_slide = {
                "type": pending_type or "normal",
                "title": m.group(1),
                "content_lines": [],
                "charts": [],
                "is_title_slide": False,
            }
            pending_type = None
            i += 1
            continue

        # ── Empty lines after type declaration: skip, don't create slide ──
        if pending_type is not None and not stripped:
            i += 1
            continue

        # ── Non-empty content after type declaration (before heading) ──
        if pending_type is not None and stripped:
            # Create slide with pending type, add content
            if current_slide is not None and (current_slide["content_lines"] or current_slide["charts"]):
                slides.append(current_slide)
            current_slide = {
                "type": pending_type,
                "title": "",
                "content_lines": [],
                "charts": [],
                "is_title_slide": (pending_type == "title"),
            }
            pending_type = None

        # ── Regular content ──
        ensure_slide()
        current_slide["content_lines"].append(line)
        i += 1

    if current_slide is not None:
        slides.append(current_slide)

    # if no slides at all, create one empty
    if not slides:
        slides.append({
            "type": "normal",
            "title": "",
            "content_lines": [],
            "charts": [],
            "is_title_slide": False,
        })

    return slides


# ── HTML 渲染 ────────────────────────────────────────────────────────

def render_content_lines(lines):
    """Render markdown lines to simple HTML."""
    html_parts = []
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # Empty line
        if not stripped:
            html_parts.append("")
            i += 1
            continue

        # Lists (unordered)
        if stripped.startswith("- ") or stripped.startswith("* "):
            html_parts.append("<ul>")
            while i < len(lines) and (lines[i].strip().startswith("- ") or lines[i].strip().startswith("* ")):
                item = lines[i].strip()[2:]
                html_parts.append(f"<li>{_inline_md(item)}</li>")
                i += 1
            html_parts.append("</ul>")
            continue

        # Numbered lists
        m = re.match(r"^\d+\.\s+(.+)$", stripped)
        if m:
            html_parts.append("<ol>")
            while i < len(lines):
                m2 = re.match(r"^\d+\.\s+(.+)$", lines[i].strip())
                if not m2:
                    break
                html_parts.append(f"<li>{_inline_md(m2.group(1))}</li>")
                i += 1
            html_parts.append("</ol>")
            continue

        # Blockquote
        if stripped.startswith(">"):
            quote_lines = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                q = lines[i].strip()
                if q.startswith("> "):
                    q = q[2:]
                elif q == ">":
                    q = ""
                quote_lines.append(_inline_md(q))
                i += 1
            html_parts.append(f"<blockquote>{'<br>'.join(quote_lines)}</blockquote>")
            continue

        # ── Headings H3-H6 ──
        m_h = re.match(r"^(#{3,6})\s+(.+)$", stripped)
        if m_h:
            level = len(m_h.group(1))
            html_parts.append(f"<h{level}>{_inline_md(m_h.group(2))}</h{level}>")
            i += 1
            continue

        # ── Horizontal rule ──
        if re.match(r"^(-{3,}|\*{3,}|_{3,})\s*$", stripped):
            html_parts.append("<hr>")
            i += 1
            continue

        # ── Table ──
        if stripped.startswith("|") and re.search(r"\|", stripped):
            table_rows = []
            table_headers = []
            is_header_row = False
            is_separator = False
            header_row = None
            while i < len(lines):
                t_line = lines[i].strip()
                if not t_line.startswith("|"):
                    break
                # Check separator row: |---|---|
                if re.match(r"^\|[\s\-:]+\|", t_line):
                    is_separator = True
                    # Parse alignment from separator
                    cells = [c.strip() for c in t_line.split("|")[1:-1]]
                    table_headers = [
                        {"align": "left" if ":" not in c else ("center" if c.startswith(":") and c.endswith(":") else "right")}
                        for c in cells
                    ]
                    i += 1
                    continue
                cells = [c.strip() for c in t_line.split("|")[1:-1]]
                if not is_separator and header_row is None:
                    header_row = cells
                elif is_separator or header_row is not None:
                    table_rows.append(cells)
                i += 1

            if table_rows or (header_row and not is_separator):
                # If no separator found, treat first row as header
                if header_row and not is_separator:
                    headers = header_row
                    rows = table_rows
                elif header_row:
                    headers = header_row
                    rows = table_rows
                else:
                    headers = []
                    rows = table_rows

                tbl = ["<table>"]
                if headers:
                    tbl.append("<thead><tr>")
                    for j, h in enumerate(headers):
                        align = table_headers[j]["align"] if j < len(table_headers) else ""
                        style = f' style="text-align:{align}"' if align else ""
                        tbl.append(f"<th{style}>{_inline_md(h)}</th>")
                    tbl.append("</tr></thead>")
                if rows:
                    tbl.append("<tbody>")
                    for row in rows:
                        tbl.append("<tr>")
                        for j, cell in enumerate(row):
                            align = table_headers[j]["align"] if j < len(table_headers) else ""
                            style = f' style="text-align:{align}"' if align else ""
                            tbl.append(f"<td{style}>{_inline_md(cell)}</td>")
                        tbl.append("</tr>")
                    tbl.append("</tbody>")
                tbl.append("</table>")
                html_parts.append("".join(tbl))
                continue

        # ── Fallback: paragraph ──
        html_parts.append(f"<p>{_inline_md(stripped)}</p>")
        i += 1

    return "\n".join(html_parts)


def _inline_md(text):
    """Convert inline Markdown to HTML."""
    # Code
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    # Bold + Italic
    text = re.sub(r"\*\*\*(.+?)\*\*\*", r"<strong><em>\1</em></strong>", text)
    # Bold
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    # Italic
    text = re.sub(r"\*(.+?)\*", r"<em>\1</em>", text)
    return text


def _chart_config_to_echarts(cfg):
    """Convert beautiful-ppt chart config to ECharts option."""
    chart_type = cfg.get("type", "bar")
    data = cfg.get("data", [])
    labels = cfg.get("label", [])
    title = cfg.get("title", "")
    show_value = cfg.get("showValue", True)
    theme_vars = {
        "chart1": "var(--be-clr-chart-1)",
        "chart2": "var(--be-clr-chart-2)",
        "chart3": "var(--be-clr-chart-3)",
        "chart4": "var(--be-clr-chart-4)",
        "chartPos": "var(--be-clr-chart-pos)",
        "chartNeg": "var(--be-clr-chart-neg)",
        "chartGrid": "var(--be-clr-chart-grid)",
    }

    if not data:
        return {"title": {"text": title, "left": "center"}, "xAxis": {}, "yAxis": {}, "series": []}

    # auto-generate labels if not provided
    if not labels:
        labels = [str(i + 1) for i in range(len(data) if isinstance(data, list) and not isinstance(data[0], list) else len(data))]

    is_multi = isinstance(data, list) and len(data) > 0 and isinstance(data[0], list)
    series_names = cfg.get("seriesName", [])

    base_option = {
        "title": {"text": title, "textStyle": {"color": "var(--be-clr-text-primary)"}, "left": "center"},
        "tooltip": {"trigger": "axis", "backgroundColor": "var(--be-clr-bg-elevated)", "borderColor": "var(--be-clr-border)"},
        "grid": {"left": "3%", "right": "4%", "bottom": "3%", "containLabel": True},
    }

    if chart_type == "bar":
        if is_multi:
            series = [
                {
                    "name": series_names[j] if j < len(series_names) else f"系列{j+1}",
                    "type": "bar",
                    "data": [v if v is not None else 0 for v in data[j]],
                    "itemStyle": {"color": f"var(--be-clr-chart-{j+1})"},
                    "label": {"show": show_value, "position": "top", "color": "var(--be-clr-text-primary)"},
                }
                for j in range(len(data))
            ]
        else:
            series = [{
                "type": "bar",
                "data": [v if v is not None else 0 for v in data],
                "itemStyle": {"color": "var(--be-clr-chart-1)"},
                "label": {"show": show_value, "position": "top", "color": "var(--be-clr-text-primary)"},
            }]
        base_option["xAxis"] = {
            "type": "category",
            "data": labels,
            "axisLabel": {"color": "var(--be-clr-text-secondary)"},
            "axisLine": {"lineStyle": {"color": "var(--be-clr-chart-grid)"}},
        }
        base_option["yAxis"] = {
            "type": "value",
            "axisLabel": {"color": "var(--be-clr-text-secondary)"},
            "splitLine": {"lineStyle": {"color": "var(--be-clr-chart-grid)"}},
        }
        base_option["series"] = series

    elif chart_type in ("line", "lines"):
        if is_multi:
            series = [
                {
                    "name": series_names[j] if j < len(series_names) else f"系列{j+1}",
                    "type": "line",
                    "data": [v if v is not None else 0 for v in data[j]],
                    "lineStyle": {"color": f"var(--be-clr-chart-{j+1})"},
                    "itemStyle": {"color": f"var(--be-clr-chart-{j+1})"},
                    "smooth": cfg.get("smooth", True),
                    "areaStyle": {"color": {"type": "linear", "x": 0, "y": 0, "x2": 0, "y2": 1, "colorStops": [{"offset": 0, "color": f"var(--be-clr-chart-{j+1})"}, {"offset": 1, "color": "transparent"}]}} if cfg.get("area", False) else None,
                    "label": {"show": show_value, "color": "var(--be-clr-text-primary)"},
                }
                for j in range(len(data))
            ]
        else:
            series = [{
                "type": "line",
                "data": [v if v is not None else 0 for v in data],
                "lineStyle": {"color": "var(--be-clr-chart-1)"},
                "itemStyle": {"color": "var(--be-clr-chart-1)"},
                "smooth": cfg.get("smooth", True),
                "areaStyle": {"color": {"type": "linear", "x": 0, "y": 0, "x2": 0, "y2": 1, "colorStops": [{"offset": 0, "color": "var(--be-clr-chart-1)"}, {"offset": 1, "color": "transparent"}]}} if cfg.get("area", False) else None,
                "label": {"show": show_value, "color": "var(--be-clr-text-primary)"},
            }]
        base_option["xAxis"] = {
            "type": "category",
            "data": labels,
            "axisLabel": {"color": "var(--be-clr-text-secondary)"},
            "axisLine": {"lineStyle": {"color": "var(--be-clr-chart-grid)"}},
        }
        base_option["yAxis"] = {
            "type": "value",
            "axisLabel": {"color": "var(--be-clr-text-secondary)"},
            "splitLine": {"lineStyle": {"color": "var(--be-clr-chart-grid)"}},
        }
        base_option["series"] = series

    elif chart_type in ("pie", "piechart"):
        pie_data = []
        for j, val in enumerate(data):
            lbl = labels[j] if j < len(labels) else f"项{j+1}"
            pie_data.append({"value": val, "name": lbl, "itemStyle": {"color": f"var(--be-clr-chart-{(j % 4) + 1})"}})
        series = [{
            "type": "pie",
            "radius": cfg.get("innerRadius", 0) if cfg.get("innerRadius") else ("40%" if cfg.get("roseType") else "50%"),
            "center": ["50%", "55%"],
            "data": pie_data,
            "label": {"show": True, "formatter": "{b}: {d}%", "color": "var(--be-clr-text-primary)"},
            "roseType": cfg.get("roseType", ""),
        }]
        base_option["series"] = series
        base_option["tooltip"] = {"trigger": "item", "formatter": "{b}: {c} ({d}%)"}

    return base_option


def render_slide(slide, index, total):
    """Render a single slide as HTML div."""
    slide_type = slide["type"]
    title = slide["title"]
    content_html = render_content_lines(slide["content_lines"])
    charts = slide["charts"]

    classes = ["slide"]
    if slide["is_title_slide"]:
        classes.append("slide-title")
    else:
        classes.append(f"slide-{slide_type}")

    # Build content
    parts = []

    # Title bar (for non-title slides)
    if title and not slide["is_title_slide"]:
        parts.append(f'<div class="slide-header"><h2 class="slide-title-text">{title}</h2></div>')

    # Main content
    content_divs = []

    if content_html.strip():
        content_divs.append(f'<div class="slide-content">{content_html}</div>')

    # Charts
    for ci, chart in enumerate(charts):
        echarts_opt = _chart_config_to_echarts(chart)
        chart_id = f"chart-{index}-{ci}"
        echarts_json = json.dumps(echarts_opt, ensure_ascii=False)
        content_divs.append(f'<div id="{chart_id}" class="chart-container" style="width:{chart.get("width","100%")};height:{chart.get("height","400px")}" data-echarts=\'{echarts_json}\'></div>')

    if content_divs:
        parts.append(f'<div class="slide-body">{"".join(content_divs)}</div>')

    # Slide number
    parts.append(f'<div class="slide-number">{index + 1}/{total}</div>')

    return f'<div class="{" ".join(classes)}" data-slide="{index}">{"".join(parts)}</div>'


def render_title_slide(slide, index, total):
    """Render title slide (typically first). Supports embedded charts."""
    title = slide["title"] or "演示标题"
    subtitle = "\n".join(slide["content_lines"])
    subtitle_html = _inline_md(subtitle) if subtitle else ""
    charts = slide["charts"]

    parts = [
        '<div class="slide slide-title" data-slide="0">',
    ]

    # ── 有图表时：标题区在上，图表区在下 ──
    if charts:
        parts.append('<div class="title-container" style="margin-bottom:24px;">')
        parts.append(f'<h1 class="title-hero">{title}</h1>')
        if subtitle_html:
            parts.append(f'<p class="title-subtitle">{subtitle_html}</p>')
        parts.append('<div class="title-accent"></div>')
        parts.append('</div>')
        # Charts below title
        content_divs = []
        for ci, chart in enumerate(charts):
            echarts_opt = _chart_config_to_echarts(chart)
            chart_id = f"chart-{index}-{ci}"
            echarts_json = json.dumps(echarts_opt, ensure_ascii=False)
            content_divs.append(
                f'<div id="{chart_id}" class="chart-container" '
                f'style="width:{chart.get("width","100%")};height:{chart.get("height","400px")}" '
                f"data-echarts='{echarts_json}'></div>"
            )
        parts.append(f'<div class="slide-body">{"".join(content_divs)}</div>')
    else:
        # ── 无图表时保持原有纯标题布局（向后兼容） ──
        parts.append('<div class="title-container">')
        parts.append(f'<h1 class="title-hero">{title}</h1>')
        if subtitle_html:
            parts.append(f'<p class="title-subtitle">{subtitle_html}</p>')
        parts.append('<div class="title-accent"></div>')
        parts.append('</div>')

    parts.append(f'<div class="slide-number">{index + 1}/{total}</div>')
    parts.append('</div>')
    return "\n".join(parts)


def generate_html(slides, theme_key="dark-business"):
    """Generate complete HTML from slides."""
    theme = THEMES.get(theme_key, THEMES["dark-business"])
    theme_css = theme["css"]
    total = len(slides)

    # Render each slide
    slide_htmls = []
    for i, slide in enumerate(slides):
        if slide["is_title_slide"] or (i == 0 and slide["type"] == "title"):
            slide_htmls.append(render_title_slide(slide, i, total))
        else:
            slide_htmls.append(render_slide(slide, i, total))

    slides_html = "\n".join(slide_htmls)

    # ── ECharts: inline tree-shaken build if any slide has charts ──
    has_charts = any(slide["charts"] for slide in slides)
    echarts_script = ""
    if has_charts:
        inline_path = os.path.join(
            os.path.dirname(__file__), "..", "build", "echarts-inline.min.js"
        )
        inline_path = os.path.normpath(os.path.abspath(inline_path))
        if os.path.exists(inline_path):
            with open(inline_path, "r", encoding="utf-8") as f:
                echarts_content = f.read()
            echarts_script = f"<script>{echarts_content}</script>"
        else:
            # Fallback to CDN if inline build not found
            echarts_script = (
                '<script src="https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js">'
                "</script>"
            )

    return f'''<!DOCTYPE html>
<html lang="zh-CN" data-theme="{theme_key}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{slides[0]["title"] if slides else "演示"}</title>
{echarts_script}
<style>
  /* ── Reset & Base ── */
  *, *::before, *::after {{ margin: 0; padding: 0; box-sizing: border-box; }}
  html, body {{ width: 100%; height: 100%; overflow: hidden; font-family: var(--be-font-body); }}

  /* ── Theme ── */
{theme_css}

  /* ── Deck Container ── */
  .deck {{ width: 100vw; height: 100vh; position: relative; overflow: hidden; background: var(--be-clr-bg-page); }}

  /* ── Slides ── */
  .slide {{
    position: absolute; top: 0; left: 0; width: 100%; height: 100%;
    display: flex; flex-direction: column; justify-content: center;
    padding: var(--be-sp-page);
    opacity: 0; pointer-events: none;
    transition: opacity var(--be-anm-duration) var(--be-anm-easing);
    background: var(--be-clr-bg-page); color: var(--be-clr-text-primary);
    overflow-y: auto;
  }}
  .slide.active {{ opacity: 1; pointer-events: auto; }}

  /* ── Title Slide ── */
  .slide-title {{ text-align: center; justify-content: center; align-items: center; }}
  .title-container {{ max-width: 80%; }}
  .title-hero {{ font-size: var(--be-fs-hero); font-weight: 700; font-family: var(--be-font-display); color: var(--be-clr-text-primary); margin-bottom: 24px; line-height: 1.2; }}
  .title-subtitle {{ font-size: var(--be-fs-h3); color: var(--be-clr-text-secondary); margin-bottom: 40px; line-height: 1.6; }}
  .title-accent {{ width: 80px; height: 4px; background: var(--be-clr-accent); margin: 0 auto; border-radius: 2px; }}

  /* ── Slide Header ── */
  .slide-header {{ border-bottom: 2px solid var(--be-clr-accent); padding-bottom: 12px; margin-bottom: 24px; }}
  .slide-title-text {{ font-size: var(--be-fs-h2); color: var(--be-clr-accent); font-weight: 600; }}

  /* ── Slide Body ── */
  .slide-body {{ flex: 1; display: flex; flex-direction: column; gap: var(--be-sp-gap); }}
  .slide-content {{ font-size: var(--be-fs-body); line-height: 1.7; color: var(--be-clr-text-primary); }}
  .slide-content p {{ margin-bottom: 12px; }}
  .slide-content ul, .slide-content ol {{ margin: 8px 0 12px 24px; }}
  .slide-content li {{ margin-bottom: 6px; }}
  .slide-content blockquote {{
    border-left: 4px solid var(--be-clr-accent); padding: 12px 16px;
    margin: 16px 0; background: var(--be-clr-bg-surface); border-radius: 0 6px 6px 0;
    color: var(--be-clr-text-secondary); font-style: italic;
  }}
  .slide-content code {{
    background: var(--be-clr-bg-surface); padding: 2px 6px; border-radius: 4px;
    font-family: var(--be-font-mono); font-size: 0.9em; color: var(--be-clr-accent);
  }}
  .slide-content strong {{ color: var(--be-clr-text-primary); }}
  .slide-content strong em {{ color: var(--be-clr-accent); }}
  .slide-content table {{
    width: 100%; border-collapse: collapse; margin: 12px 0;
    font-size: var(--be-fs-small, 14px);
  }}
  .slide-content th, .slide-content td {{
    padding: 8px 12px; border: 1px solid var(--be-clr-border);
    text-align: left;
  }}
  .slide-content th {{
    background: var(--be-clr-bg-surface);
    color: var(--be-clr-accent); font-weight: 600;
  }}
  .slide-content td {{ color: var(--be-clr-text-primary); }}
  .slide-content hr {{
    border: none; border-top: 1px solid var(--be-clr-divider);
    margin: 16px 0;
  }}
  .slide-content h3, .slide-content h4, .slide-content h5, .slide-content h6 {{
    color: var(--be-clr-text-primary); margin: 16px 0 8px;
  }}
  .slide-content h3 {{ font-size: var(--be-fs-h3, 22px); }}
  .slide-content h4 {{ font-size: var(--be-fs-h4, 18px); }}

  /* ── Slide Number ── */
  .slide-number {{
    position: absolute; bottom: 20px; right: 24px;
    font-size: var(--be-fs-small); color: var(--be-clr-text-tertiary);
    font-family: var(--be-font-mono);
  }}

  /* ── Chart ── */
  .chart-container {{ width: 100%; min-height: 300px; margin: 8px 0; }}

  /* ── Navigation ── */
  .nav-hint {{
    position: absolute; bottom: 20px; left: 50%; transform: translateX(-50%);
    display: flex; gap: 8px; align-items: center;
    opacity: 0; transition: opacity 0.3s ease;
  }}
  .deck:hover .nav-hint, .deck.show-nav .nav-hint {{ opacity: 1; }}
  .nav-dot {{
    width: 10px; height: 10px; border-radius: 50%;
    background: var(--be-clr-border); cursor: pointer;
    transition: all 0.2s ease;
  }}
  .nav-dot.active {{ background: var(--be-clr-accent); width: 24px; border-radius: 5px; }}
  .nav-dot:hover {{ background: var(--be-clr-accent-subtle); }}

  /* ── Click zones ── */
  .click-zone {{
    position: absolute; top: 0; height: 100%; width: 40%;
    cursor: pointer; z-index: 10;
  }}
  .click-zone.prev {{ left: 0; }}
  .click-zone.next {{ right: 0; }}

  /* ── Keyboard shortcut hint ── */
  .key-hint {{
    position: absolute; bottom: 20px; left: 24px;
    font-size: 11px; color: var(--be-clr-text-tertiary);
    opacity: 0; transition: opacity 0.3s;
  }}
  .deck:hover .key-hint {{ opacity: 0.5; }}

  /* ── Responsive ── */
  @media (max-width: 768px) {{
    .slide {{ padding: 24px; }}
    .title-hero {{ font-size: 32px; }}
    .slide-title-text {{ font-size: 22px; }}
  }}
</style>
</head>
<body>
<div class="deck" id="deck">
  {slides_html}
  <div class="click-zone prev" onclick="navigate(-1)"></div>
  <div class="click-zone next" onclick="navigate(1)"></div>
  <div class="nav-hint" id="navHint"></div>
  <div class="key-hint">← → 键盘翻页</div>
</div>

<script>
  // ── State ──
  let current = 0;
  const slides = document.querySelectorAll('.slide');
  const totalSlides = slides.length;
  const navHint = document.getElementById('navHint');

  // ── Navigation ──
  function navigate(dir) {{
    const next = Math.max(0, Math.min(totalSlides - 1, current + dir));
    if (next === current) return;
    slides[current].classList.remove('active');
    slides[next].classList.add('active');
    current = next;
    updateNavDots();
  }}

  function goTo(index) {{
    if (index < 0 || index >= totalSlides) return;
    slides[current].classList.remove('active');
    slides[index].classList.add('active');
    current = index;
    updateNavDots();
  }}

  // ── ECharts ──
  function initCharts() {{
    document.querySelectorAll('[data-echarts]').forEach(el => {{
      try {{
        const opt = JSON.parse(el.dataset.echarts);
        // Resolve CSS variable references
        const resolved = resolveCSSVars(opt);
        const chart = echarts.init(el, null, {{ renderer: 'canvas' }});
        chart.setOption(resolved);
        // Resize on window resize
        new ResizeObserver(() => chart.resize()).observe(el);
      }} catch(e) {{
        console.warn('Chart init failed:', e);
        el.innerHTML = '<div style="padding:20px;text-align:center;color:var(--be-clr-text-tertiary)">图表加载失败</div>';
      }}
    }});
  }}

  function resolveCSSVars(obj) {{
    const style = getComputedStyle(document.documentElement);
    if (typeof obj === 'string') {{
      return obj.replace(/var\\(--[^)]+\\)/g, m => {{
        const name = m.slice(4, -1).trim();
        return style.getPropertyValue(name) || m;
      }});
    }}
    if (Array.isArray(obj)) return obj.map(resolveCSSVars);
    if (obj && typeof obj === 'object') {{
      const result = {{}};
      for (const [k, v] of Object.entries(obj)) {{
        result[k] = resolveCSSVars(v);
      }}
      return result;
    }}
    return obj;
  }}

  // ── Nav Dots ──
  function buildNavDots() {{
    navHint.innerHTML = '';
    for (let i = 0; i < totalSlides; i++) {{
      const dot = document.createElement('span');
      dot.className = 'nav-dot' + (i === 0 ? ' active' : '');
      dot.onclick = () => goTo(i);
      navHint.appendChild(dot);
    }}
  }}

  function updateNavDots() {{
    document.querySelectorAll('.nav-dot').forEach((dot, i) => {{
      dot.classList.toggle('active', i === current);
    }});
  }}

  // ── Keyboard ──
  document.addEventListener('keydown', (e) => {{
    if (e.key === 'ArrowRight' || e.key === 'ArrowDown' || e.key === ' ') {{ e.preventDefault(); navigate(1); }}
    if (e.key === 'ArrowLeft' || e.key === 'ArrowUp') {{ e.preventDefault(); navigate(-1); }}
    if (e.key === 'Home') {{ goTo(0); }}
    if (e.key === 'End') {{ goTo(totalSlides - 1); }}
  }});

  // ── Touch ──
  let touchStartX = 0;
  document.getElementById('deck').addEventListener('touchstart', (e) => {{ touchStartX = e.touches[0].clientX; }});
  document.getElementById('deck').addEventListener('touchend', (e) => {{
    const diff = e.changedTouches[0].clientX - touchStartX;
    if (Math.abs(diff) > 50) navigate(diff < 0 ? 1 : -1);
  }});

  // ── Init ──
  slides[0].classList.add('active');
  buildNavDots();
  initCharts();
</script>
</body>
</html>'''


# ── CLI ──────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="beautiful-ppt scaffold — MD → 16:9 HTML")
    parser.add_argument("input", nargs="?", default=None, help="输入 Markdown 文件路径")
    parser.add_argument("-o", "--output", default=None, help="输出 HTML 文件路径（默认: input.html）")
    parser.add_argument("--theme", default="dark-business", choices=list(THEMES.keys()),
                        help=f"主题 ({' / '.join(THEMES.keys())})")
    parser.add_argument("--list-themes", action="store_true", help="列出可用主题")
    args = parser.parse_args()

    if args.list_themes:
        print("可用主题:")
        for key, t in THEMES.items():
            print(f"  {key}  — {t['name']}")
        return

    if not args.input:
        parser.print_help()
        sys.exit(1)

    if not os.path.exists(args.input):
        print(f"❌ 输入文件不存在: {args.input}")
        sys.exit(1)

    with open(args.input, "r", encoding="utf-8") as f:
        text = f.read()

    slides = parse_markdown(text)
    html = generate_html(slides, args.theme)

    output_path = args.output or (os.path.splitext(args.input)[0] + ".html")
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"✅ 生成了 {len(slides)} 页演示 → {output_path}")
    print(f"   主题: {THEMES[args.theme]['name']} ({args.theme})")
    print(f"   打开方式: open {output_path}")


if __name__ == "__main__":
    main()
