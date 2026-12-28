#!/usr/bin/env python3
"""
diesel_product.py - Diesel product link -> complete product details in JSON.

USAGE
    python diesel_product.py "<product link>" "<output.json>"
    python diesel_product.py "<product link>"          (it will ask for the JSON file name)
    python diesel_product.py                           (it will ask for both)

EXAMPLE
    python diesel_product.py "https://diesel.com/en-us/jackets/j-glory-t92-black/A265890KICX900.html" jacket.json

WHAT IT DOES
    1. Opens the product page (browser-like TLS fingerprint, so the site does not
       block the request as a bot).
    2. Reads the product id (pid) from the link.
    3. Calls the same "product-variation" JSON endpoint the website itself uses.
    4. Parses the page HTML with parsel's Selector + XPath to get the embedded
       data (JSON-LD, utag_data, description, composition, care instructions,
       size chart link, breadcrumbs).
    5. Writes one JSON file containing a clean "product" summary, page data and
       the complete raw API response ("everything").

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
# Small helpers                                                               #
# --------------------------------------------------------------------------- #
IMPERSONATIONS = ("chrome", "chrome131", "safari")
REQUEST_TIMEOUT = 45


def clean_text(value) -> str:
    """Collapse all whitespace (including newlines/tabs) to single spaces."""
    return " ".join((value or "").split())


def xp_class(name: str) -> str:
    """XPath condition that matches an element having the exact CSS class `name`."""
    return f'contains(concat(" ", normalize-space(@class), " "), " {name} ")'


def xp_text(node) -> str:
    """All descendant text of a Selector node, whitespace-collapsed."""
    return clean_text(" ".join(node.xpath(".//text()").getall()))


def origin_of(url: str) -> str:
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}"


def abs_url(url, origin: str):
    """Turn a site-relative URL ("/on/demandware...") into an absolute URL."""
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
    """Get the product id, e.g. .../A265890KICX900.html -> A265890KICX900."""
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
# HTTP                                                                        #
# --------------------------------------------------------------------------- #
def fetch_page(link: str):
    """Open the product page; returns (session, response). Retries with a few
    browser fingerprints because Akamai sometimes blocks one of them."""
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
        except Exception as exc:  # network/TLS errors
            last_error = str(exc)
        time.sleep(1.5)
    raise RuntimeError(f"Could not open the product page ({last_error}).")


def variation_candidates(html: str, page_url: str):
    """Find the product-variation endpoint used by this country's site.
    Example: https://diesel.com/en-us/product-variation"""
    candidates = []

    # Absolute URLs already present in the page, e.g.
    #   https://diesel.com/en-us/product-variation?dwvar_...&pid=...
    for m in re.finditer(r'((?:https?:)?//[^"\'\s<>]+?/product-variation)\?', html):
        candidates.append(urljoin(page_url, m.group(1)))

    # Site-relative URLs, e.g. "/en-us/product-variation?..."
    for m in re.finditer(r'(["\'])(/[^"\'\s<>]*?/product-variation)\?', html):
        candidates.append(urljoin(page_url, m.group(2)))

    # Fallbacks built from the page's own URL structure.
    parsed = urlparse(page_url)
    segments = [s for s in parsed.path.split("/") if s]
    if segments:
        candidates.append(f"{parsed.scheme}://{parsed.netloc}/{segments[0]}/product-variation")
    candidates.append(f"{parsed.scheme}://{parsed.netloc}/product-variation")

    return unique(candidates)


def fetch_variation(session, bases, pid: str, referer: str):
    """Call the product-variation JSON endpoint. Returns (json, errors)."""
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
# Parsing: product-variation API                                              #
# --------------------------------------------------------------------------- #
def parse_images(product: dict, origin: str):
    """Main product gallery images, as absolute URLs."""
    out = []
    seen = set()
    for im in (product.get("images") or {}).get("large") or []:
        url = abs_url(im.get("urlLarge") or im.get("absURL") or im.get("url"), origin)
        if not url or url in seen:
            continue
        seen.add(url)
        out.append(
            {
                "url": url,
                "url_medium": abs_url(im.get("urlMedium"), origin) if im.get("urlMedium") else None,
                "url_small": abs_url(im.get("urlSmall"), origin) if im.get("urlSmall") else None,
                "alt": im.get("alt"),
                "title": im.get("title"),
                "index": im.get("index"),
            }
        )
    return out


def parse_price(product: dict):
    price = product.get("price") or {}
    sales = price.get("sales") or {}
    listing = price.get("list") or {}
    amount = sales.get("value")
    list_amount = listing.get("value") if isinstance(listing, dict) else None
    return {
        "amount": amount,
        "currency": sales.get("currency") or listing.get("currency"),
        "formatted": sales.get("formatted") or listing.get("formatted"),
        "decimal": sales.get("decimalPrice"),
        "list_amount": list_amount,
        "list_formatted": listing.get("formatted") if isinstance(listing, dict) else None,
        "on_sale": bool(list_amount is not None and amount is not None and list_amount > amount),
        "further_markdown": sales.get("furtherMarkdown"),
    }


def parse_variation_attributes(product: dict, origin: str):
    """Returns (all_attributes, colors, sizes)."""
    all_attributes = []
    colors = []
    sizes = []

    for va in product.get("variationAttributes") or []:
        attr_id = va.get("attributeId") or va.get("id")
        values = []
        for v in va.get("values") or []:
            item = {
                "id": v.get("id"),
                "value": v.get("value"),
                "name": v.get("displayValue"),
                "selected": bool(v.get("selected")),
                "available": bool(v.get("selectable")),
            }
            if v.get("url"):
                item["url"] = abs_url(v.get("url"), origin)
            if v.get("hexColor"):
                item["swatch_css"] = v.get("hexColor")
            imgs = []
            for im in (v.get("images") or {}).get("large") or []:
                iu = abs_url(im.get("absURL") or im.get("urlLarge") or im.get("url"), origin)
                if iu:
                    imgs.append({"url": iu, "alt": im.get("alt"), "title": im.get("title")})
            if imgs:
                item["images"] = imgs
            values.append(item)

            if attr_id == "color":
                colors.append(
                    {
                        "id": item["id"],
                        "name": item["name"],
                        "selected": item["selected"],
                        "available": item["available"],
                        "swatch_css": item.get("swatch_css"),
                        "url": item.get("url"),
                        "images": [i["url"] for i in imgs],
                    }
                )
            elif attr_id == "size":
                sizes.append(
                    {
                        "id": item["id"],
                        "name": item["name"],
                        "selected": item["selected"],
                        "available": item["available"],
                        "url": item.get("url"),
                    }
                )

        all_attributes.append(
            {
                "id": attr_id,
                "name": va.get("displayName"),
                "swatchable": va.get("swatchable"),
                "values": values,
            }
        )

    return all_attributes, colors, sizes


def parse_attributes(product: dict):
    """Custom attributes (e.g. Fit guide JSON) in a readable form."""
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


def parse_json_maybe(value):
    if isinstance(value, str) and value.strip().startswith(("{", "[")):
        try:
            return json.loads(value)
        except Exception:
            return value
    return value


# --------------------------------------------------------------------------- #
# Parsing: the HTML page (parsel Selector + XPath)                            #
# --------------------------------------------------------------------------- #
def extract_page_data(sel: Selector, html: str, page_url: str):
    origin = origin_of(page_url)

    # ---- JSON-LD blocks (schema.org Product + BreadcrumbList) -------------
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
        (x for x in json_ld_all if isinstance(x, dict) and "Product" in str(x.get("@type"))),
        None,
    )
    breadcrumb_ld = next(
        (x for x in json_ld_all if isinstance(x, dict) and "BreadcrumbList" in str(x.get("@type"))),
        None,
    )

    breadcrumbs = []
    if breadcrumb_ld:
        for el in breadcrumb_ld.get("itemListElement") or []:
            item = el.get("item") or {}
            breadcrumbs.append(
                {"position": el.get("position"), "name": item.get("name"), "url": item.get("@id")}
            )

    # ---- window.utag_data = { ... }; ----------------------------------------
    utag_data = None
    m = re.search(r"window\.utag_data\s*=\s*(\{.*?\})\s*;", html, re.S)
    if m:
        try:
            utag_data = json.loads(m.group(1))
        except Exception:
            utag_data = None

    # ---- Meta / title -------------------------------------------------------
    title = clean_text(" ".join(sel.xpath("//title//text()").getall())) or None
    meta_description = sel.xpath('//meta[@name="description"]/@content').get()
    canonical_url = sel.xpath('//link[@rel="canonical"]/@href').get()
    h1 = clean_text(" ".join(sel.xpath("//h1//text()").getall())) or None

    # ---- Description accordion ---------------------------------------------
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
    fitting_xp = (
        f'//*[{xp_class("product-fitting")}]'
        f'//p[{xp_class("description")}]'
    )
    for p_node in sel.xpath(fitting_xp):
        t = xp_text(p_node)
        if t:
            fitting_notes.append(t)

    # ---- Materials & details / care instructions ---------------------------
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
    care_xp = f'//*[{xp_class("care-instruction")}]'
    for ci in sel.xpath(care_xp):
        txt_values = ci.xpath(f'.//*[{xp_class("care-instruction-text")}]//text()').getall()
        txt = clean_text(" ".join(txt_values))
        if not txt:
            txt = xp_text(ci)
        if not txt:
            continue
        imgs = ci.xpath(".//img")
        care_title = None
        if imgs:
            care_title = imgs[0].attrib.get("alt") or imgs[0].attrib.get("title")
        if not any(c["description"] == txt for c in care_instructions):
            care_instructions.append({"title": care_title, "description": txt})

    size_chart_url = sel.xpath(
        '//*[@id="size-guide-panel" or @data-component="SizeChartTrigger"]/@data-href'
    ).get()
    if size_chart_url:
        size_chart_url = abs_url(size_chart_url, origin)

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
        # kept for the "raw" section
        "_all_json_ld": json_ld_all,
    }


# --------------------------------------------------------------------------- #
# Building the final JSON                                                     #
# --------------------------------------------------------------------------- #
def pick(*values):
    """First value that is not None / empty."""
    for v in values:
        if v is None:
            continue
        if isinstance(v, (str, list, dict)) and len(v) == 0:
            continue
        return v
    return None


def build_clean_product(api: dict, pid: str, page_url: str, page: dict):
    origin = origin_of(page_url)
    p = api.get("product") or {}
    all_attrs, colors, sizes = parse_variation_attributes(p, origin)

    selected_color = p.get("selectedColor") or {}
    api_care = []
    for c in p.get("careInstructions") or []:
        if isinstance(c, dict) and c.get("description"):
            api_care.append({"title": c.get("title"), "description": c.get("description")})

    details = page.get("details_list") or []
    if not details and p.get("shortDescription"):
        details = [x.strip() for x in str(p["shortDescription"]).split(";") if x.strip()]

    composition = page.get("composition") or []
    if not composition and p.get("editorialComposition"):
        composition = [p["editorialComposition"]]

    selected_url = p.get("selectedProductUrl")
    product_url = abs_url(selected_url, origin) if selected_url else page_url

    brand_ld = (page.get("json_ld_product") or {}).get("brand")
    if isinstance(brand_ld, dict):
        brand_ld = brand_ld.get("name")

    return {
        "id": pick(p.get("id"), pid),
        "master_id": p.get("masterID"),
        "style_code": pick(page.get("style_id"), p.get("masterID")),
        "name": p.get("productName"),
        "name_for_tile": p.get("productNameForTile"),
        "name_with_attributes": p.get("productNameWithAttributes"),
        "brand": pick(p.get("brand"), brand_ld),
        "gender": p.get("gender"),
        "product_type": p.get("productType"),
        "rating": p.get("rating"),
        "available": p.get("available"),
        "in_stock": (p.get("availability") or {}).get("isStock"),
        "availability": p.get("availability"),

        "price": parse_price(p),

        "selected_color": {
            "id": selected_color.get("ID") or selected_color.get("value"),
            "name": selected_color.get("displayValue"),
        },
        "colors": colors,
        "sizes": sizes,

        "images": parse_images(p, origin),

        "description": {
            "short": p.get("shortDescription"),
            "long": pick(p.get("longDescription"), page.get("long_description")),
            "product_short": p.get("productShortDescription"),
            "editorial_composition": p.get("editorialComposition"),
            "short_editorial_composition": p.get("shortEditorialComposition"),
            "style_id": pick(page.get("style_id"), p.get("masterID")),
            "details": details,
            "composition": composition,
            "care_instructions": pick(api_care, page.get("care_instructions")) or [],
            "size_and_fit_notes": p.get("sizeAndFitNotes") or [],
            "size_and_fit": page.get("fitting_notes") or [],
            "model": p.get("modelImageSize"),
            "fitting": p.get("fittingInfo"),
        },

        "category": p.get("category"),
        "category_ids_path": p.get("categoryIdsPath"),
        "breadcrumbs": page.get("breadcrumbs") or [],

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

        "attributes": parse_attributes(p),
        "fit_guide": parse_json_maybe(p.get("guideJson")),
        "size_chart": {
            "id": pick(p.get("sizeChart"), p.get("sizeChartId")),
            "url": page.get("size_chart_url"),
            "raw": parse_json_maybe(p.get("sizeChartJson")),
        },

        "variation_attributes": all_attrs,
        "variants_raw": p.get("variants"),

        "quantity": {
            "selected": p.get("selectedQuantity"),
            "min": p.get("minOrderQuantity"),
            "max": p.get("maxOrderQuantity"),
        },

        "urls": {
            "product_page": page_url,
            "selected_variant": product_url,
        },
    }


def build_page_only_product(page: dict, final_url: str):
    """Fallback when the product-variation endpoint is unreachable: use whatever
    is embedded in the page (JSON-LD + utag_data)."""
    pld = page.get("json_ld_product") or {}
    utag = page.get("utag_data") or {}
    offers = pld.get("offers") if isinstance(pld.get("offers"), dict) else {}

    def first(val):
        if isinstance(val, list):
            return val[0] if val else None
        return val

    price_amount = None
    if offers.get("price") is not None:
        try:
            price_amount = float(offers["price"])
        except Exception:
            price_amount = offers.get("price")

    return {
        "id": pld.get("sku"),
        "master_id": first(utag.get("product_id")),
        "style_code": first(utag.get("product_id")),
        "name": pld.get("name"),
        "brand": (pld.get("brand") or {}).get("name") if isinstance(pld.get("brand"), dict) else None,
        "product_type": page.get("h1"),
        "rating": None,
        "available": None,
        "price": {
            "amount": price_amount,
            "currency": offers.get("priceCurrency"),
            "formatted": None,
            "decimal": offers.get("price"),
            "list_amount": None,
            "list_formatted": None,
            "on_sale": None,
        },
        "images": [{"url": u, "url_medium": None, "url_small": None, "alt": pld.get("name"), "title": None, "index": str(i)}
                   for i, u in enumerate(pld.get("image") or []) if u],
        "description": {
            "short": pld.get("description"),
            "long": page.get("long_description"),
            "product_short": pld.get("name"),
            "editorial_composition": None,
            "short_editorial_composition": None,
            "style_id": page.get("style_id"),
            "details": page.get("details_list") or [],
            "composition": page.get("composition") or [],
            "care_instructions": page.get("care_instructions") or [],
            "size_and_fit_notes": [],
            "size_and_fit": page.get("fitting_notes") or [],
            "model": None,
            "fitting": None,
        },
        "colors": [],
        "sizes": [],
        "category": {"id": first(utag.get("product_category")), "name": None},
        "category_ids_path": [first(utag.get("product_category"))] if first(utag.get("product_category")) else [],
        "breadcrumbs": page.get("breadcrumbs") or [],
        "tags": [],
        "badges": {"badge_text": None, "tile_side_badge": None, "sale_badge": None, "new_product_badge": None,
                   "private_badge": None, "coming_soon_badge": None, "show_unisex_badge": None},
        "promotions": [],
        "attributes": [],
        "fit_guide": None,
        "size_chart": {"id": None, "url": page.get("size_chart_url"), "raw": None},
        "variation_attributes": [],
        "variants_raw": None,
        "quantity": {"selected": 1, "min": None, "max": None},
        "urls": {"product_page": final_url, "selected_variant": final_url},
    }


def scrape_product(link: str) -> dict:
    link = normalize_link(link)

    print("[1/3] Opening product page ...")
    session, resp = fetch_page(link)
    page_url = resp.url
    html = resp.text
    sel = Selector(text=html)

    print("[2/3] Reading product data ...")
    page = extract_page_data(sel, html, page_url)

    pid_final = extract_pid(page_url)
    pid_original = extract_pid(link)
    pids = [p for p in unique([pid_final, pid_original]) if p]

    api = None
    api_errors = []
    used_endpoint = None
    for pid in pids:
        bases = variation_candidates(html, page_url)
        api, api_errors = fetch_variation(session, bases, pid, page_url)
        if api:
            used_endpoint = pid
            break

    if api is None:
        print("[warn] Product-variation API could not be reached; saving data from the page only.")
        for err in api_errors:
            print(f"       {err}")
        clean = build_page_only_product(page, page_url)
        pid_used = pid_final or pid_original
    else:
        pid_used = api.get("product", {}).get("id") or pid_final or pid_original
        clean = build_clean_product(api, pid_used, page_url, page)

    all_json_ld = page.pop("_all_json_ld", [])

    doc = {
        "source_url": link,
        "final_url": page_url,
        "scraped_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "product_id": pid_used,
        "pid_from_link": pid_final or pid_original,
        "product": clean,
        "page": page,
        "raw": {
            "product_variation_api": api,
            "product_variation_endpoint": (
                f"{origin_of(page_url)}/.../product-variation?pid={used_endpoint or pid_used}&quantity=1" if api else None
            ),
            "json_ld": all_json_ld,
            "utag_data": page.get("utag_data"),
        },
    }
    if api is None:
        doc["raw"]["api_errors"] = api_errors

    return doc


# --------------------------------------------------------------------------- #
# Main                                                                        #
# --------------------------------------------------------------------------- #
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
        print("=== Diesel product scraper ===")
        link = input("Product link: ").strip()
        out_name = input("JSON file name to save (e.g. product.json): ").strip()

    try:
        link = normalize_link(link)
    except ValueError as exc:
        print(f"[error] {exc}")
        return 2

    if not out_name:
        pid_hint = extract_pid(link) or "product"
        out_name = f"{pid_hint}.json"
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

    product = doc["product"]
    colors = product.get("colors") or []
    sizes = product.get("sizes") or []
    price = (product.get("price") or {}).get("formatted")
    print("")
    print("Saved successfully!")
    print(f"  File    : {out_path}")
    print(f"  Product : {product.get('name')}")
    print(f"  ID      : {doc.get('product_id')}")
    if price:
        print(f"  Price   : {price}")
    print(f"  Images  : {len(product.get('images') or [])}")
    print(f"  Colors  : {len(colors)}   Sizes: {len(sizes)}")
    print(f"  Size    : {os.path.getsize(out_path) / 1024:.1f} KB")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nCancelled.")
        raise SystemExit(130)
