#!/usr/bin/env python3
"""
diesel_product_v2.py - Diesel product link -> clean, flat product JSON.

This is a NEW file; diesel_product.py is left untouched.

USAGE
    python diesel_product_v2.py "<product link>" "<output.json>"
    python diesel_product_v2.py "<product link>"          (asks for the JSON file name)
    python diesel_product_v2.py                           (asks for both)

OUTPUT (one JSON file)
    product_id, pid_from_link, product_url, product_name, brand, is_available,
    price, mrp, discount, discount_percent, currency,
    colors, color_ids, sizes, selected_size, images, description,
    sections {DESCRIPTION, DETAILS, MATERIALS & CARE INSTRUCTION, HOUSE OF DIESEL, ...},
    breadcrumbs [{name, link}] (+ city/country if present in the data),
    rating, reviews (only from already-fetched data - no extra request),
    variants (color x size combinations with availability + selected flags),
    extra (any other fields returned by the site: short description, category,
           tags, badges, fit guide, attributes, ... automatically collected).

Only 2 requests are made: the product HTML page and the product-variation JSON
that the website itself uses.

REQUIREMENTS (auto-installed on first run if missing)
    curl_cffi, parsel
"""

from __future__ import annotations

import importlib
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from urllib.parse import parse_qs, urljoin, urlparse


# --------------------------------------------------------------------------- #
# Dependencies                                                                #
# --------------------------------------------------------------------------- #
def _ensure_package(pip_name: str, module_name: str) -> None:
    try:
        importlib.import_module(module_name)
    except ImportError:
        print(f"[setup] Installing missing package '{pip_name}' ...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", pip_name])


_ensure_package("curl_cffi", "curl_cffi")
_ensure_package("parsel", "parsel")

from curl_cffi import requests as creq  # noqa: E402
from parsel import Selector  # noqa: E402


# --------------------------------------------------------------------------- #
# Helpers                                                                     #
# --------------------------------------------------------------------------- #
IMPERSONATIONS = ("chrome", "chrome131", "safari")
REQUEST_TIMEOUT = 45


def clean_text(value) -> str:
    return " ".join((value or "").split())


def xp_class(name: str) -> str:
    return f'contains(concat(" ", normalize-space(@class), " "), " {name} ")'


def xp_text(node) -> str:
    return clean_text(" ".join(node.xpath(".//text()").getall()))


def origin_of(url: str) -> str:
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}"


def abs_url(url, origin: str):
    if not url:
        return url
    if url.startswith("//"):
        return "https:" + url
    if url.startswith("/"):
        return origin + url
    return url


def unique(items):
    seen = set()
    out = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def snake_case(name: str) -> str:
    s1 = re.sub(r"(.)([A-Z][a-z]+)", r"\1_\2", name)
    return re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s1).lower()


def first_not_empty(*values):
    for v in values:
        if v is None:
            continue
        if isinstance(v, (str, list, dict)) and len(v) == 0:
            continue
        return v
    return None


def parse_json_maybe(value):
    if isinstance(value, str) and value.strip().startswith(("{", "[")):
        try:
            return json.loads(value)
        except Exception:
            return value
    return value


def normalize_link(link: str) -> str:
    link = (link or "").strip().strip('"').strip("'")
    if not link:
        raise ValueError("No product link was given.")
    if not link.lower().startswith(("http://", "https://")):
        link = "https://" + link
    host = (urlparse(link).netloc or "").lower().split(":")[0]
    if not (host == "diesel.com" or host.endswith(".diesel.com")):
        raise ValueError(f"'{link}' is not a diesel.com product link.")
    return link


def extract_pid(url: str):
    parsed = urlparse(url)
    m = re.search(r"/([^/]+)\.html?$", parsed.path, re.I)
    if m:
        return m.group(1)
    qs = parse_qs(parsed.query)
    if qs.get("pid"):
        return qs["pid"][0]
    parts = [p for p in parsed.path.split("/") if p]
    return parts[-1] if parts else None


# --------------------------------------------------------------------------- #
# HTTP (only 2 requests)                                                      #
# --------------------------------------------------------------------------- #
def fetch_page(link: str):
    last_error = None
    for imp in IMPERSONATIONS:
        try:
            session = creq.Session(impersonate=imp)
            resp = session.get(
                link,
                timeout=REQUEST_TIMEOUT,
                headers={
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "Accept-Language": "en-US,en;q=0.9",
                },
            )
            if resp.status_code == 200 and "html" in resp.headers.get("content-type", "").lower():
                return session, resp
            last_error = f"HTTP {resp.status_code}"
        except Exception as exc:
            last_error = str(exc)
        time.sleep(1.5)
    raise RuntimeError(f"Could not open the product page ({last_error}).")


def variation_candidates(html: str, page_url: str):
    candidates = []
    for m in re.finditer(r'((?:https?:)?//[^"\'\s<>]+?/product-variation)\?', html):
        candidates.append(urljoin(page_url, m.group(1)))
    for m in re.finditer(r'(["\'])(/[^"\'\s<>]*?/product-variation)\?', html):
        candidates.append(urljoin(page_url, m.group(2)))

    parsed = urlparse(page_url)
    segments = [s for s in parsed.path.split("/") if s]
    if segments:
        candidates.append(f"{parsed.scheme}://{parsed.netloc}/{segments[0]}/product-variation")
    candidates.append(f"{parsed.scheme}://{parsed.netloc}/product-variation")
    return unique(candidates)


def fetch_variation(session, bases, pid: str, referer: str):
    headers = {
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "Accept-Language": "en-US,en;q=0.9",
        "X-Requested-With": "XMLHttpRequest",
        "Referer": referer,
    }
    errors = []
    for base in bases:
        try:
            resp = session.get(
                base,
                params={"pid": pid, "quantity": "1"},
                headers=headers,
                timeout=REQUEST_TIMEOUT,
            )
            content_type = resp.headers.get("content-type", "").lower()
            body = resp.text or ""
            if resp.status_code == 200 and ("json" in content_type or body.lstrip().startswith("{")):
                data = resp.json()
                if isinstance(data, dict) and data.get("product"):
                    return data, errors
            errors.append(f"{base} -> HTTP {resp.status_code}")
        except Exception as exc:
            errors.append(f"{base} -> {exc}")
    return None, errors


# --------------------------------------------------------------------------- #
# Page parsing with parsel Selector + XPath                                   #
# --------------------------------------------------------------------------- #
def extract_page_data(sel: Selector, html: str, page_url: str):
    origin = origin_of(page_url)

    # JSON-LD
    json_ld_all = []
    for raw in sel.xpath('//script[@type="application/ld+json"]/text()').getall():
        raw = raw.strip()
        if not raw:
            continue
        try:
            obj = json.loads(raw)
        except Exception:
            continue
        if isinstance(obj, list):
            json_ld_all.extend(obj)
        else:
            json_ld_all.append(obj)

    product_ld = next(
        (x for x in json_ld_all if isinstance(x, dict) and "Product" in str(x.get("@type"))), None
    )
    breadcrumb_ld = next(
        (x for x in json_ld_all if isinstance(x, dict) and "BreadcrumbList" in str(x.get("@type"))), None
    )

    breadcrumbs = []
    if breadcrumb_ld:
        for el in breadcrumb_ld.get("itemListElement") or []:
            item = el.get("item") or {}
            crumb = {
                "name": first_not_empty(item.get("name"), el.get("name")),
                "link": first_not_empty(item.get("@id"), item.get("url"), el.get("url")),
            }
            # city / country only when the source data provides them
            for extra_key in ("city", "country"):
                if item.get(extra_key):
                    crumb[extra_key] = item[extra_key]
                elif el.get(extra_key):
                    crumb[extra_key] = el[extra_key]
            breadcrumbs.append({k: v for k, v in crumb.items() if v is not None})

    # utag_data
    utag_data = None
    m = re.search(r"window\.utag_data\s*=\s*(\{.*?\})\s*;", html, re.S)
    if m:
        try:
            utag_data = json.loads(m.group(1))
        except Exception:
            utag_data = None

    title = clean_text(" ".join(sel.xpath("//title//text()").getall())) or None
    meta_description = sel.xpath('//meta[@name="description"]/@content').get()
    canonical_url = sel.xpath('//link[@rel="canonical"]/@href').get()
    h1 = clean_text(" ".join(sel.xpath("//h1//text()").getall())) or None

    # ---- Description block (Description accordion) --------------------------
    long_description_html = None
    style_id = None
    descr = sel.xpath(f'//*[{xp_class("product-description")}]')
    if descr:
        first = descr[0]
        desc_el = first.xpath(f'.//div[{xp_class("description")}]')
        if desc_el:
            long_description_html = xp_text(desc_el[0]) or None
        id_values = first.xpath(f'.//*[{xp_class("pdp_master-id")}]//text()').getall()
        if id_values:
            style_id = clean_text(" ".join(id_values)).replace("ID:", "").strip() or None

    fitting_notes = []
    for p_node in sel.xpath(f'//*[{xp_class("product-fitting")}]//p[{xp_class("description")}]'):
        t = xp_text(p_node)
        if t:
            fitting_notes.append(t)

    # ---- Composition / details / care (also used in sections) --------------
    composition = []
    details_list = []
    for block in sel.xpath(f'//*[{xp_class("product-composition-element")}]'):
        for li in block.xpath(".//li"):
            t = xp_text(li)
            if not t:
                continue
            if t.lower().startswith("composition"):
                comp = t.split(":", 1)[1].strip() if ":" in t else t
                if comp and comp not in composition:
                    composition.append(comp)
            elif t not in details_list:
                details_list.append(t)

    care_instructions = []
    for ci in sel.xpath(f'//*[{xp_class("care-instruction")}]'):
        txt_values = ci.xpath(f'.//*[{xp_class("care-instruction-text")}]//text()').getall()
        txt = clean_text(" ".join(txt_values)) or xp_text(ci)
        if not txt:
            continue
        imgs = ci.xpath(".//img")
        care_title = (imgs[0].attrib.get("alt") or imgs[0].attrib.get("title")) if imgs else None
        if not any(c["description"] == txt for c in care_instructions):
            care_instructions.append({"title": care_title, "description": txt})

    size_chart_url = sel.xpath(
        '//*[@id="size-guide-panel" or @data-component="SizeChartTrigger"]/@data-href'
    ).get()
    if size_chart_url:
        size_chart_url = abs_url(size_chart_url, origin)

    sections = extract_sections(sel, origin)

    return {
        "title": title,
        "meta_description": meta_description,
        "canonical_url": canonical_url,
        "h1": h1,
        "json_ld_product": product_ld,
        "breadcrumbs": breadcrumbs,
        "utag_data": utag_data,
        "long_description": long_description_html,
        "style_id": style_id,
        "fitting_notes": fitting_notes,
        "composition": composition,
        "details_list": details_list,
        "care_instructions": care_instructions,
        "size_chart_url": size_chart_url,
        "sections": sections,
    }


def extract_sections(sel: Selector, origin: str):
    """Dynamically read every accordion block on the product page, e.g.
    DESCRIPTION, DETAILS MATERIALS & CARE INSTRUCTION, HOUSE OF DIESEL,
    plus any other block the site shows."""
    sections = {}

    groups = sel.xpath(f'//*[{xp_class("pdp_menu-details__group")}]')
    for idx, group in enumerate(groups, 1):
        title = clean_text(
            " ".join(
                group.xpath(f'.//h3[{xp_class("pdp_menu-details__title")}]//text()').getall()
            )
        )
        key = (title or f"SECTION {idx}").upper()
        base_key, n = key, 2
        while key in sections:
            key = f"{base_key} ({n})"
            n += 1

        panels = group.xpath(f'.//*[{xp_class("pdp_menu-details__values")}]')
        content = panels[0] if panels else group

        entry = {"title": title or None}

        # description paragraph + style ID
        desc_blocks = content.xpath(f'.//*[{xp_class("product-description")}]')
        if desc_blocks:
            first = desc_blocks[0]
            d_el = first.xpath(f'.//div[{xp_class("description")}]')
            if d_el:
                entry["description"] = xp_text(d_el[0]) or None
            id_vals = first.xpath(f'.//*[{xp_class("pdp_master-id")}]//text()').getall()
            if id_vals:
                entry["style_id"] = clean_text(" ".join(id_vals)).replace("ID:", "").strip() or None

        fitting = []
        for p_node in content.xpath(f'.//*[{xp_class("product-fitting")}]//p[{xp_class("description")}]'):
            t = xp_text(p_node)
            if t:
                fitting.append(t)
        if fitting:
            entry["fitting"] = fitting

        size_chart = content.xpath(
            './/*[@id="size-guide-panel" or @data-component="SizeChartTrigger"]/@data-href'
        ).get()
        if size_chart:
            entry["size_chart_url"] = abs_url(size_chart, origin)

        mats = content.xpath(f'.//*[{xp_class("product-composition-element")}]')
        if mats:
            comp, det = [], []
            for block in mats:
                for li in block.xpath(".//li"):
                    t = xp_text(li)
                    if not t:
                        continue
                    if t.lower().startswith("composition"):
                        c = t.split(":", 1)[1].strip() if ":" in t else t
                        if c and c not in comp:
                            comp.append(c)
                    elif t not in det:
                        det.append(t)
            if comp:
                entry["composition"] = comp
            if det:
                entry["details"] = det

        care = []
        for ci in content.xpath(f'.//*[{xp_class("care-instruction")}]'):
            vals = ci.xpath(f'.//*[{xp_class("care-instruction-text")}]//text()').getall()
            txt = clean_text(" ".join(vals)) or xp_text(ci)
            if not txt:
                continue
            imgs = ci.xpath(".//img")
            c_title = (imgs[0].attrib.get("alt") or imgs[0].attrib.get("title")) if imgs else None
            if not any(c["description"] == txt for c in care):
                care.append({"title": c_title, "description": txt})
        if care:
            entry["care_instructions"] = care

        # list-style blocks such as "HOUSE OF DIESEL" perks
        items = []
        for it in content.xpath(f'.//*[{xp_class("hod-item")}]'):
            t_vals = it.xpath(".//h2//text() | .//h3//text() | .//h4//text()").getall()
            d_vals = it.xpath(".//p//text()").getall()
            item = {"title": clean_text(" ".join(t_vals)) or None,
                    "description": clean_text(" ".join(d_vals)) or None}
            if item["title"] or item["description"]:
                items.append(item)
        if items:
            entry["items"] = items

        text = xp_text(content)
        if text:
            entry["text"] = text

        sections[key] = entry

    # Fallback if the accordion markup is absent or changed
    if not sections:
        if sel.xpath(f'//*[{xp_class("product-description")}]'):
            sections["DESCRIPTION"] = {"title": "Description"}
        if sel.xpath(f'//*[{xp_class("product-composition-element")}]'):
            sections["DETAILS, MATERIALS & CARE INSTRUCTION"] = {
                "title": "Details, materials & care instruction"
            }

    return sections


# --------------------------------------------------------------------------- #
# API data parsing                                                            #
# --------------------------------------------------------------------------- #
def parse_images(product: dict, origin: str):
    out, seen = [], set()
    for im in (product.get("images") or {}).get("large") or []:
        url = abs_url(im.get("urlLarge") or im.get("absURL") or im.get("url"), origin)
        if url and url not in seen:
            seen.add(url)
            out.append(url)
    return out


def parse_price(product: dict):
    price = product.get("price") or {}
    sales = price.get("sales") or {}
    listing = price.get("list") or {}
    amount = sales.get("value")
    list_amount = listing.get("value") if isinstance(listing, dict) else None

    def num(v):
        try:
            return float(v) if v is not None else None
        except Exception:
            return None

    price_num = num(amount)
    list_num = num(list_amount)

    if price_num is not None:
        mrp_num = list_num if (list_num is not None and list_num >= price_num) else price_num
    else:
        mrp_num = list_num
    discount_num = None
    discount_pct = None
    if price_num is not None and mrp_num is not None:
        discount_num = round(max(mrp_num - price_num, 0), 2)
        discount_pct = round(discount_num / mrp_num * 100, 2) if mrp_num else 0.0

    return {
        "price": price_num,
        "price_formatted": sales.get("formatted"),
        "mrp": mrp_num,
        "mrp_formatted": listing.get("formatted") if list_num is not None else sales.get("formatted"),
        "discount": discount_num,
        "discount_percent": discount_pct,
        "currency": sales.get("currency") or (listing.get("currency") if isinstance(listing, dict) else None),
        "raw_price": price,
    }


def parse_variation_attributes(product: dict, origin: str):
    colors, sizes = [], []
    for va in product.get("variationAttributes") or []:
        attr_id = va.get("attributeId") or va.get("id")
        for v in va.get("values") or []:
            if attr_id == "color":
                imgs = []
                for im in (v.get("images") or {}).get("large") or []:
                    iu = abs_url(im.get("absURL") or im.get("urlLarge") or im.get("url"), origin)
                    if iu:
                        imgs.append(iu)
                colors.append(
                    {
                        "id": v.get("id"),
                        "name": v.get("displayValue"),
                        "selected": bool(v.get("selected")),
                        "available": bool(v.get("selectable")),
                        "swatch_css": v.get("hexColor"),
                        "url": abs_url(v.get("url"), origin) if v.get("url") else None,
                        "images": unique(imgs),
                    }
                )
            elif attr_id == "size":
                sizes.append(
                    {
                        "id": v.get("id"),
                        "name": v.get("displayValue"),
                        "selected": bool(v.get("selected")),
                        "available": bool(v.get("selectable")),
                        "url": abs_url(v.get("url"), origin) if v.get("url") else None,
                    }
                )
    return colors, sizes


def build_variants(colors, sizes, variants_raw):
    """Combine colors and sizes into a variant list.

    Size availability for the currently selected colour comes directly from the
    size attribute. Availability for other colours is recovered from the API's
    `variants.result` blocks (one block per colour) when they can be matched;
    otherwise it stays null (unknown) - no extra requests are made.
    """
    variants = []

    if not colors and not sizes:
        return variants

    if colors and sizes:
        availability = {}
        result = (variants_raw or {}).get("result") or []
        n = len(sizes)
        if result and n and len(result) % n == 0:
            blocks = [result[i:i + n] for i in range(0, len(result), n)]
            size_ids = [s["id"] for s in sizes]
            sel_color_id = next((c["id"] for c in colors if c["selected"]), None)

            def block_sig(block):
                return [(b.get("value"), bool(b.get("isAvailable"))) for b in block]

            selected_sig = [(s["id"], bool(s["available"])) for s in sizes]
            remaining = list(range(len(blocks)))

            # 1) find the block that belongs to the selected colour
            matched = None
            if sel_color_id is not None:
                for bi in remaining:
                    sig = block_sig(blocks[bi])
                    if [v for v, _ in sig] == size_ids and sig == selected_sig:
                        matched = bi
                        break
                if matched is not None:
                    for b in blocks[matched]:
                        availability[(sel_color_id, b.get("value"))] = bool(b.get("isAvailable"))
                    remaining.remove(matched)

            # 2) give the rest of the blocks to the remaining colours, in order
            other_colors = [c for c in colors if c["id"] != sel_color_id]
            if remaining and len(remaining) == len(other_colors):
                for c, bi in zip(other_colors, remaining):
                    for b in blocks[bi]:
                        availability[(c["id"], b.get("value"))] = bool(b.get("isAvailable"))
            elif matched is None and len(blocks) == len(colors):
                for c, block in zip(colors, blocks):
                    for b in block:
                        availability[(c["id"], b.get("value"))] = bool(b.get("isAvailable"))

        for c in colors:
            for s in sizes:
                if (c["id"], s["id"]) in availability:
                    avail = availability[(c["id"], s["id"])]
                elif c["selected"]:
                    avail = bool(s["available"])
                else:
                    avail = None
                variants.append(
                    {
                        "color_id": c["id"],
                        "color": c["name"],
                        "size_id": s["id"],
                        "size": s["name"],
                        "available": avail,
                        "selected": bool(c["selected"] and s["selected"]),
                    }
                )
    elif colors:
        for c in colors:
            variants.append(
                {
                    "color_id": c["id"], "color": c["name"],
                    "size_id": None, "size": None,
                    "available": c["available"], "selected": c["selected"],
                }
            )
    else:
        for s in sizes:
            variants.append(
                {
                    "color_id": None, "color": None,
                    "size_id": s["id"], "size": s["name"],
                    "available": s["available"], "selected": s["selected"],
                }
            )

    return variants


def parse_attributes(product: dict):
    groups = []
    for group in product.get("attributes") or []:
        if not isinstance(group, dict):
            continue
        attrs = []
        for a in group.get("attributes") or []:
            raw_value = a.get("value")
            parsed_value = raw_value
            if isinstance(raw_value, list):
                converted = []
                for entry in raw_value:
                    if isinstance(entry, str) and entry.strip().startswith(("{", "[")):
                        try:
                            converted.append(json.loads(entry))
                            continue
                        except Exception:
                            pass
                    converted.append(entry)
                parsed_value = converted[0] if len(converted) == 1 else converted
            attrs.append({"label": a.get("label"), "value": parsed_value})
        groups.append({"id": group.get("ID"), "name": group.get("name"), "attributes": attrs})
    return groups


def reviews_from_existing_data(product: dict, product_ld: dict | None):
    """Reviews only if already present in the fetched API/JSON-LD - never makes
    an extra request."""
    for key in ("reviews", "reviewCount", "ratingCount", "reviewSummary"):
        val = product.get(key)
        if val not in (None, "", [], {}):
            return val
    if product_ld:
        for key in ("review", "aggregateRating"):
            val = product_ld.get(key)
            if val not in (None, "", [], {}):
                return val
    return None


# --------------------------------------------------------------------------- #
# Build the final JSON                                                        #
# --------------------------------------------------------------------------- #
MAPPED_API_KEYS = {
    "id", "masterID", "productName", "productNameForTile", "productNameWithAttributes",
    "brand", "gender", "productType", "rating", "available", "availability", "price",
    "selectedColor", "variationAttributes", "images", "longDescription", "shortDescription",
    "productShortDescription", "editorialComposition", "shortEditorialComposition",
    "careInstructions", "sizeAndFitNotes", "category", "categoryIdsPath", "tags",
    "promotions", "attributes", "guideJson", "sizeChart", "sizeChartId", "sizeChartJson",
    "variants", "selectedQuantity", "minOrderQuantity", "maxOrderQuantity", "selectedProductUrl",
    "badgeText", "tileSideBadge", "saleBadge", "newProductBadge", "privateBadge",
    "comingSoonBadge", "showUnisexBadge", "modelImageSize", "fittingInfo",
}
SKIP_EXTRA_KEYS = {"giftLivingWrapperHTML", "sdd", "denimWidgetImage", "BadgeObject", "renderedPrice"}


def collect_extra_fields(product: dict, page: dict):
    """Fields from the API/page not already placed in the main output keys."""
    out = {}
    for k, v in product.items():
        if k in MAPPED_API_KEYS or k in SKIP_EXTRA_KEYS:
            continue
        if k.startswith("rendered"):
            continue
        if v in (None, "", [], {}):
            continue
        out[snake_case(k)] = v
    return out


def build_document(api: dict, pid_from_link: str | None, final_pid: str | None,
                   page_url: str, page: dict) -> dict:
    origin = origin_of(page_url)
    p = (api or {}).get("product") or {}
    pld = page.get("json_ld_product") or {}

    # ---- identity -----------------------------------------------------------
    product_id = first_not_empty(p.get("id"), pid_from_link, final_pid)
    product_url = first_not_empty(page.get("canonical_url"), page_url)

    # ---- availability -------------------------------------------------------
    api_available = p.get("available")
    if api_available is None:
        offers = pld.get("offers") if isinstance(pld.get("offers"), dict) else {}
        avail_str = str(offers.get("availability") or "").lower()
        if avail_str:
            api_available = "outofstock" not in avail_str and "soldout" not in avail_str
    is_available = bool(api_available) if api_available is not None else None

    # ---- price --------------------------------------------------------------
    price_info = parse_price(p) if p else {
        "price": None, "price_formatted": None, "mrp": None, "mrp_formatted": None,
        "discount": None, "discount_percent": None, "currency": None, "raw_price": None,
    }
    if price_info["price"] is None and isinstance(pld.get("offers"), dict):
        offers = pld["offers"]
        raw_price = offers.get("price")
        try:
            val = float(raw_price) if raw_price is not None else None
        except Exception:
            val = None
        price_info.update({
            "price": val, "price_formatted": None, "mrp": val, "mrp_formatted": None,
            "discount": 0.0 if val is not None else None,
            "discount_percent": 0.0 if val is not None else None,
            "currency": offers.get("priceCurrency"),
        })

    # ---- colours / sizes / variants ----------------------------------------
    colors, sizes = parse_variation_attributes(p, origin) if p else ([], [])

    # fallback: if API unavailable use JSON-LD (no colours/sizes there)
    selected_color = p.get("selectedColor") or {}
    selected_size_obj = next((s for s in sizes if s["selected"]), None)
    selected_size = selected_size_obj["name"] if selected_size_obj else None

    variants = build_variants(colors, sizes, p.get("variants"))

    # ---- images -------------------------------------------------------------
    images = parse_images(p, origin) if p else []
    if not images:
        images = list(pld.get("image") or [])

    # ---- description --------------------------------------------------------
    description = first_not_empty(
        p.get("longDescription"), page.get("long_description"), pld.get("description")
    )

    # ---- sections (all accordions are read dynamically from the page) ------
    sections = page.get("sections") or {}

    # ---- breadcrumbs --------------------------------------------------------
    breadcrumbs = []
    for bc in page.get("breadcrumbs") or []:
        crumb = {"name": bc.get("name"), "link": bc.get("link")}
        for key in ("city", "country"):
            if bc.get(key):
                crumb[key] = bc[key]
        breadcrumbs.append(crumb)

    # ---- brand / rating / reviews ------------------------------------------
    brand_ld = pld.get("brand")
    if isinstance(brand_ld, dict):
        brand_ld = brand_ld.get("name")
    brand = first_not_empty(p.get("brand"), brand_ld)

    rating = p.get("rating")
    if rating is None and isinstance(pld.get("aggregateRating"), dict):
        rating = pld["aggregateRating"].get("ratingValue")

    reviews = reviews_from_existing_data(p, pld)

    # ---- extra dynamic data ------------------------------------------------
    style_id = first_not_empty(page.get("style_id"), p.get("masterID"))
    sel_col_id = selected_color.get("ID") or selected_color.get("value")
    sel_col_name = selected_color.get("displayValue")
    if sel_col_id is None and sel_col_name is None:
        c = next((c for c in colors if c["selected"]), None)
        if c:
            sel_col_id, sel_col_name = c["id"], c["name"]

    extra = {
        "master_id": p.get("masterID"),
        "variant_pid": final_pid,
        "style_code": style_id,
        "gender": p.get("gender"),
        "product_type": p.get("productType"),
        "selected_color": {"id": sel_col_id, "name": sel_col_name},
        "short_description": p.get("shortDescription"),
        "editorial_composition": p.get("editorialComposition"),
        "category": {
            "id": (p.get("category") or {}).get("id"),
            "name": (p.get("category") or {}).get("name"),
            "path": p.get("categoryIdsPath") or [],
        },
        "tags": [t.get("name") for t in (p.get("tags") or []) if isinstance(t, dict) and t.get("name")],
        "badges": {
            "badge_text": p.get("badgeText"),
            "tile_side_badge": p.get("tileSideBadge"),
            "sale_badge": p.get("saleBadge"),
            "new_product_badge": p.get("newProductBadge"),
            "private_badge": p.get("privateBadge"),
            "coming_soon_badge": p.get("comingSoonBadge"),
            "show_unisex_badge": p.get("showUnisexBadge"),
        },
        "promotions": p.get("promotions") or [],
        "fit_guide": parse_json_maybe(p.get("guideJson")),
        "attributes": parse_attributes(p),
        "quantity": {
            "selected": p.get("selectedQuantity"),
            "min": p.get("minOrderQuantity"),
            "max": p.get("maxOrderQuantity"),
        },
        "size_chart": {
            "id": first_not_empty(p.get("sizeChart"), p.get("sizeChartId")),
            "url": page.get("size_chart_url"),
        },
        "size_and_fit_notes": p.get("sizeAndFitNotes") or [],
        "model": p.get("modelImageSize"),
        "fitting": p.get("fittingInfo"),
        "availability_detail": p.get("availability"),
        "page_title": page.get("title"),
        "meta_description": page.get("meta_description"),
        "canonical_url": page.get("canonical_url"),
        "other_product_fields": collect_extra_fields(p, page),
    }
    # drop empty curated extras? keep them (null/[] makes schema predictable)

    return {
        "product_id": product_id,
        "pid_from_link": pid_from_link,
        "product_url": product_url,
        "product_name": first_not_empty(p.get("productName"), pld.get("name"), page.get("h1")),
        "sizes": sizes,
        "colors": colors,
        "color_ids": [c["id"] for c in colors],
        "selected_size": selected_size,
        "images": images,
        "description": description,
        "brand": brand,
        "is_available": is_available,
        "price": price_info["price"],
        "price_formatted": price_info["price_formatted"],
        "discount": price_info["discount"],
        "discount_percent": price_info["discount_percent"],
        "mrp": price_info["mrp"],
        "mrp_formatted": price_info["mrp_formatted"],
        "currency": price_info["currency"],
        "breadcrumbs": breadcrumbs,
        "rating": rating,
        "reviews": reviews,
        "variants": variants,
        "sections": sections,
        "extra": extra,
    }


# --------------------------------------------------------------------------- #
# Main flow                                                                   #
# --------------------------------------------------------------------------- #
def scrape_product(link: str) -> dict:
    link = normalize_link(link)

    print("[1/3] Opening product page ...")
    session, resp = fetch_page(link)
    page_url = resp.url
    html = resp.text
    sel = Selector(text=html)

    print("[2/3] Reading product data ...")
    page = extract_page_data(sel, html, page_url)

    pid_from_link = extract_pid(link)
    pid_final = extract_pid(page_url)
    pids = [p for p in unique([pid_final, pid_from_link]) if p]

    api = None
    api_errors = []
    for pid in pids:
        bases = variation_candidates(html, page_url)
        api, api_errors = fetch_variation(session, bases, pid, page_url)
        if api:
            break

    if api is None:
        print("[warn] product-variation API not reachable - using page data only.")
        for err in api_errors:
            print(f"       {err}")

    doc = build_document(api, pid_from_link, pid_final, page_url, page)
    doc["scraped_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if api is None:
        doc["api_errors"] = api_errors
    return doc


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    args = list(sys.argv[1:] if argv is None else argv)

    if len(args) >= 2:
        link, out_name = args[0], args[1]
    elif len(args) == 1:
        link = args[0]
        out_name = input("JSON file name to save (e.g. product.json): ").strip()
    else:
        print("=== Diesel product scraper v2 ===")
        link = input("Product link: ").strip()
        out_name = input("JSON file name to save (e.g. product.json): ").strip()

    try:
        link = normalize_link(link)
    except ValueError as exc:
        print(f"[error] {exc}")
        return 2

    if not out_name:
        out_name = f"{extract_pid(link) or 'product'}.json"
    if not out_name.lower().endswith(".json"):
        out_name += ".json"

    out_path = os.path.abspath(os.path.expanduser(out_name))
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    try:
        doc = scrape_product(link)
    except Exception as exc:
        print(f"[error] {exc}")
        return 1

    print("[3/3] Saving JSON ...")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=2)

    print("")
    print("Saved successfully!")
    print(f"  File    : {out_path}")
    print(f"  Product : {doc.get('product_name')}")
    print(f"  ID      : {doc.get('product_id')}")
    print(f"  Price   : {doc.get('price_formatted')}  (MRP: {doc.get('mrp_formatted')}, discount: {doc.get('discount')})")
    print(f"  Colors  : {len(doc.get('colors') or [])}   Sizes: {len(doc.get('sizes') or [])}   Variants: {len(doc.get('variants') or [])}")
    print(f"  Images  : {len(doc.get('images') or [])}")
    print(f"  Sections: {', '.join((doc.get('sections') or {}).keys())}")
    print(f"  Size    : {os.path.getsize(out_path) / 1024:.1f} KB")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nCancelled.")
        raise SystemExit(130)
