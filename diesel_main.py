from curl_cffi import requests
import json
from parsel import Selector
import time
import gzip


cookies = {
    'utagdb': 'false',
    'dwanonymous_06fd9c6d4fc17274b498b31014b05f19': 'abD9rOcGbLxRGoMZ53VxQpadbz',
    'sid': '_-3bNZxzdgSHj_1IHz7DlYMa8WGzjKF7n4Q',
    'dwac_9adf6f0def957648953250840e': '_-3bNZxzdgSHj_1IHz7DlYMa8WGzjKF7n4Q%3D|dw-only|||USD|false|US%2FEastern|true',
    'cquid': '||',
    '__cq_dnt': '0',
    'dw_dnt': '0',
    'dwsid': '5QTuomFcwen44J7Y8CAOkpnzxPZOoxaW4Osn1uASf-XeOXLwbKK_XIKUAvvmJXK9qGRU-KLw67oOfEhQ8sH3Lw==',
    'AI-bot-info': '0622ec922adb7b37d055b112b127f09b',
    'check': 'true',
    'AMCVS_982E985B591252110A495C70%40AdobeOrg': '1',
    'cqcid': 'abD9rOcGbLxRGoMZ53VxQpadbz',
    'GlobalE_Data': '%7B%22countryISO%22%3A%22US%22%2C%22cultureCode%22%3A%22en-US%22%2C%22currencyCode%22%3A%22USD%22%2C%22apiVersion%22%3A%222.1.4%22%7D',
    'AMCV_982E985B591252110A495C70%40AdobeOrg': '1278862251%7CMCIDTS%7C20816%7CMCMID%7C48706648519310916011232905824442995496%7CMCAAMLH-1799056986%7C12%7CMCAAMB-1799056986%7C6G1ynYcLPuiQxYZrsz_pkqfLG9yMXBpb2zX5dvJdYQJzPXImdj0y%7CMCOPTOUT-1798459387s%7CNONE%7CMCAID%7CNONE%7CvVersion%7C4.0.0',
    'dwlocation': 'en_US',
    'gvsC': 'New',
    'adms_channel': 'Typed/Bookmarked',
    'fb_test': 'B',
    'user_ips': '%7B%22106.202.126.52%22%3A%22false%22%7D',
    'partial_activation_mpluse': 'on',
    'DIESELCONSENTV2': 'c1:1%7Cc3:1%7Cc7:1%7Cc9:1%7Cc14:1%7Cts:1798452190888%7Cconsent:true',
    '__cq_uuid': 'abP7NQ66Cetq94aqbJV07xu4cS',
    '_gcl_au': '1.1.1496337495.1798452194',
    '_ga': 'GA1.1.1666721288.1798452193',
    's_cc': 'true',
    '_scid': 'j0Re7MYsLV8aGRK5082jlmNZGnaPdCBn',
    '__obref': '2ebf085a-a99a-4f7c-91a8-0cf280d1dd56',
    '_cs_c': '0',
    '_fbp': 'fb.1.1798452204388.192795001815175381',
    '__attentive_id': '0cbe4613f19f436eba16fa6beb2fcad2',
    '_attn_': 'eyJ1Ijoie1wiY29cIjoxNzk4NDUyMjA0OTY1LFwidW9cIjoxNzk4NDUyMjA0OTY1LFwibWFcIjoyMTkwMCxcImluXCI6ZmFsc2UsXCJ2YWxcIjpcIjBjYmU0NjEzZjE5ZjQzNmViYTE2ZmE2YmViMmZjYWQyXCJ9In0=',
    '__attentive_cco': '1798452204970',
    '__attentive_dv': '1',
    '_sctr': '1%7C1798396200000',
    'GlobalE_Full_Redirect': 'false',
    'kampyle_userid': '814e-ca66-92c7-11c2-ccaf-5c7c-5dc8-671f',
    'rskxRunCookie': '0',
    'rCookie': 'vg9l0d4l2qkhsbca3k5wmmy740khb',
    'kampyleUserSession': '1798452278829',
    'kampyleUserSessionsCount': '2',
    'kampyleUserPercentile': '10.34446148275132',
    's_ppv': '100',
    'aa_dslv_s': 'Less%20than%201%20day',
    's_dfa': 'diesel.prod',
    '__cq_bc': '%7B%22bblg-DieselUS%22%3A%5B%7B%22id%22%3A%22A219810AKAD%22%2C%22type%22%3A%22vgroup%22%2C%22alt_id%22%3A%22A219810AKAD9XX%22%7D%2C%7B%22id%22%3A%22DP11350PHIN%22%2C%22sku%22%3A%228057924267035%22%7D%2C%7B%22id%22%3A%22DP09850PHIN%22%2C%22sku%22%3A%228055058187663%22%7D%5D%7D',
    '_cs_mk': '0.01883493472689146_1798456429312',
    'prod_find_method': 'listing',
    'mbox': 'PC#2911971f26834806834f08ee0b639801.41_0#1861696989|session#e8a2af228d5a40099af7a9c39230b099#1798458301',
    'aa_dslv': '1798456440770',
    'aa_newrep': '1798456440772-Repeat',
    'aa_prev_page': 'us%3Aman%3Afeatures%3Alatestarrivals',
    '_scid_r': 'ksRe7MYsLV8aGRK5082jlmNZGnaPdCBnnrWw3w',
    '__cq_seg': '0~0.15!1~0.58!2~-0.07!3~-0.24!4~0.63!5~-0.10!6~-0.26!7~-0.30!8~0.06!9~0.09',
    '_uetsid': 'e631ebf002a511f28d565959a3f3664b|gbss97|2|gcd|0|2553',
    '_ga_7LBLR8C5RF': 'GS2.1.s1798456419$o2$g1$t1798456441$j38$l0$h0',
    '_ga_YT7XV1WTS6': 'GS2.1.s1798456419$o2$g1$t1798456441$j38$l0$h0',
    '__attentive_session_id': '4e7d00fa16534a35acc5e0a3b19bb987',
    '_cs_id': '73d7e4df-2dc3-aafe-dd53-20798b37ae56.1798452204.2.1798456442.1798456406.1.1832616204138.1.x',
    '__attentive_pv': '1',
    '__attentive_ss_referrer': 'https://diesel.com/en-us/earbuds/60688-wired-earbuds-wired-earbuds-pink/DP11350PHIN01.html',
    'cto_bundle': '5Vj0bl9wd0dvT1FDSjQ3bFJJQm5QaUI1SGt2dnFFY3ZmM1V4RmJDYURSeXJ1RHMxRWlsZm5pTnJCRndmamQwdzJ2MHlWOU1kNUl6bEFlRTNWZUI0T3J1RWlHckxqTGZnVW40cVpuREVKOG9wUU1SU3doQXRJdWtTcHFBand0QVhjdHlZWjFpVllHQnpsVWF6UHdRWk1iMWg4ZXclM0QlM0Q',
    '_uetvid': 'e632658002a511f2bcd7c747debc6a38|17k02rz|1798456443457|3|1|bat.bing.com/p/insights/c/j',
    'RT': '"z=1&dm=diesel.com&si=6404cf0d-1ef1-45d2-b7f3-4a105f43e6ea&ss=my76iy1v&sl=1&tt=crn&bcn=%2F%2Face8e13f.akstat.io%2F&ld=crs"',
    'lastRskxRun': '1798456451138',
    'GlobalE_Analytics': '%7B%22merchantId%22%3A1389%2C%22shopperCountryCode%22%3A%22US%22%2C%22cdn%22%3A%22https%3A%2F%2Fwebservices.global-e.com%2F%22%2C%22clientId%22%3A%22abf3f619-97f8-4b36-b72f-0b5148a3a9ca%22%2C%22sessionId%22%3A%229119e164-9914-4eb5-ab0c-fbf07c36ead3%22%2C%22sessionIdExpiry%22%3A1798458251149%2C%22configurations%22%3A%7B%7D%2C%22featureToggles%22%3A%7B%22FT_3DA%22%3Afalse%2C%22FT_3DA_UTM_SOURCE_LIST%22%3A%5B%22borderfree%22%5D%2C%22FT_3DA_STORAGE_LIFETIME%22%3A4320%2C%22FT_BF_GOOGLE_ADS%22%3Afalse%2C%22FT_BF_GOOGLE_ADS_LIFETIME%22%3A30%2C%22isOperatedByGlobalE%22%3Afalse%2C%22isPiiDataEnabled%22%3Atrue%2C%22isEventSendingDelayed%22%3Afalse%7D%2C%22lockBrowsingStartOnSessionId%22%3A%229119e164-9914-4eb5-ab0c-fbf07c36ead3%22%2C%22dataUpdatedAt%22%3A1798456451149%2C%22environment%22%3A%22PRODUCTION%22%7D',
    'kampyleSessionPageCounter': '4',
    'inside-eu2': '1595489039-7130672eabdf67e4c4a47b998fdee5532a0001b3fbe82d8668a67b08b77f7ed8-0-0',
    '_cs_s': '3.0.U.9.1798458272950',
    'aa_cvpmc_n': '%5B%5B%27Typed%2FBookmarked%27%2C%271798456491460%27%5D%5D',
    's_sq': 'diesel.prod%3D%2526pid%253Dus%25253Aman%25253Afeatures%25253Alatestarrivals%2526pidt%253D1%2526oid%253Dhttps%25253A%25252F%25252Fdiesel.com%25252Fen-us%25252Fjackets%25252Fj-five-wrd-akad-black%25252FA219810AKAD9XX.html%2526ot%253DA',
    'utag_main': 'v_id:01a2bc1a951a0023214a1580c9ca0506f0033067007e8$_sn:1$_ss:0$_st:1798458291469$dc_visit:1$vapi_domain:diesel.com$ses_id:1798452188443%3Bexp-session$_pn:7%3Bexp-session$adobe_mcid:48706648519310916011232905824442995496%3Bexp-session$aa_vid:%3Bexp-session$dc_event:8%3Bexp-session$dc_region:ap-east-1%3Bexp-session',
}

headers = {
    'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/jxl,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
    # 'accept-encoding': 'gzip, deflate, br, zstd',
    'accept-language': 'en-US,en;q=0.9',
    'cache-control': 'no-cache',
    # 'cookie': 'utagdb=false; dwanonymous_06fd9c6d4fc17274b498b31014b05f19=abD9rOcGbLxRGoMZ53VxQpadbz; sid=_-3bNZxzdgSHj_1IHz7DlYMa8WGzjKF7n4Q; dwac_9adf6f0def957648953250840e=_-3bNZxzdgSHj_1IHz7DlYMa8WGzjKF7n4Q%3D|dw-only|||USD|false|US%2FEastern|true; cquid=||; __cq_dnt=0; dw_dnt=0; dwsid=5QTuomFcwen44J7Y8CAOkpnzxPZOoxaW4Osn1uASf-XeOXLwbKK_XIKUAvvmJXK9qGRU-KLw67oOfEhQ8sH3Lw==; AI-bot-info=0622ec922adb7b37d055b112b127f09b; check=true; AMCVS_982E985B591252110A495C70%40AdobeOrg=1; cqcid=abD9rOcGbLxRGoMZ53VxQpadbz; GlobalE_Data=%7B%22countryISO%22%3A%22US%22%2C%22cultureCode%22%3A%22en-US%22%2C%22currencyCode%22%3A%22USD%22%2C%22apiVersion%22%3A%222.1.4%22%7D; AMCV_982E985B591252110A495C70%40AdobeOrg=1278862251%7CMCIDTS%7C20816%7CMCMID%7C48706648519310916011232905824442995496%7CMCAAMLH-1799056986%7C12%7CMCAAMB-1799056986%7C6G1ynYcLPuiQxYZrsz_pkqfLG9yMXBpb2zX5dvJdYQJzPXImdj0y%7CMCOPTOUT-1798459387s%7CNONE%7CMCAID%7CNONE%7CvVersion%7C4.0.0; dwlocation=en_US; gvsC=New; adms_channel=Typed/Bookmarked; fb_test=B; user_ips=%7B%22106.202.126.52%22%3A%22false%22%7D; partial_activation_mpluse=on; DIESELCONSENTV2=c1:1%7Cc3:1%7Cc7:1%7Cc9:1%7Cc14:1%7Cts:1798452190888%7Cconsent:true; __cq_uuid=abP7NQ66Cetq94aqbJV07xu4cS; _gcl_au=1.1.1496337495.1798452194; _ga=GA1.1.1666721288.1798452193; s_cc=true; _scid=j0Re7MYsLV8aGRK5082jlmNZGnaPdCBn; __obref=2ebf085a-a99a-4f7c-91a8-0cf280d1dd56; _cs_c=0; _fbp=fb.1.1798452204388.192795001815175381; __attentive_id=0cbe4613f19f436eba16fa6beb2fcad2; _attn_=eyJ1Ijoie1wiY29cIjoxNzk4NDUyMjA0OTY1LFwidW9cIjoxNzk4NDUyMjA0OTY1LFwibWFcIjoyMTkwMCxcImluXCI6ZmFsc2UsXCJ2YWxcIjpcIjBjYmU0NjEzZjE5ZjQzNmViYTE2ZmE2YmViMmZjYWQyXCJ9In0=; __attentive_cco=1798452204970; __attentive_dv=1; _sctr=1%7C1798396200000; GlobalE_Full_Redirect=false; kampyle_userid=814e-ca66-92c7-11c2-ccaf-5c7c-5dc8-671f; rskxRunCookie=0; rCookie=vg9l0d4l2qkhsbca3k5wmmy740khb; kampyleUserSession=1798452278829; kampyleUserSessionsCount=2; kampyleUserPercentile=10.34446148275132; s_ppv=100; aa_dslv_s=Less%20than%201%20day; s_dfa=diesel.prod; __cq_bc=%7B%22bblg-DieselUS%22%3A%5B%7B%22id%22%3A%22A219810AKAD%22%2C%22type%22%3A%22vgroup%22%2C%22alt_id%22%3A%22A219810AKAD9XX%22%7D%2C%7B%22id%22%3A%22DP11350PHIN%22%2C%22sku%22%3A%228057924267035%22%7D%2C%7B%22id%22%3A%22DP09850PHIN%22%2C%22sku%22%3A%228055058187663%22%7D%5D%7D; _cs_mk=0.01883493472689146_1798456429312; prod_find_method=listing; mbox=PC#2911971f26834806834f08ee0b639801.41_0#1861696989|session#e8a2af228d5a40099af7a9c39230b099#1798458301; aa_dslv=1798456440770; aa_newrep=1798456440772-Repeat; aa_prev_page=us%3Aman%3Afeatures%3Alatestarrivals; _scid_r=ksRe7MYsLV8aGRK5082jlmNZGnaPdCBnnrWw3w; __cq_seg=0~0.15!1~0.58!2~-0.07!3~-0.24!4~0.63!5~-0.10!6~-0.26!7~-0.30!8~0.06!9~0.09; _uetsid=e631ebf002a511f28d565959a3f3664b|gbss97|2|gcd|0|2553; _ga_7LBLR8C5RF=GS2.1.s1798456419$o2$g1$t1798456441$j38$l0$h0; _ga_YT7XV1WTS6=GS2.1.s1798456419$o2$g1$t1798456441$j38$l0$h0; __attentive_session_id=4e7d00fa16534a35acc5e0a3b19bb987; _cs_id=73d7e4df-2dc3-aafe-dd53-20798b37ae56.1798452204.2.1798456442.1798456406.1.1832616204138.1.x; __attentive_pv=1; __attentive_ss_referrer=https://diesel.com/en-us/earbuds/60688-wired-earbuds-wired-earbuds-pink/DP11350PHIN01.html; cto_bundle=5Vj0bl9wd0dvT1FDSjQ3bFJJQm5QaUI1SGt2dnFFY3ZmM1V4RmJDYURSeXJ1RHMxRWlsZm5pTnJCRndmamQwdzJ2MHlWOU1kNUl6bEFlRTNWZUI0T3J1RWlHckxqTGZnVW40cVpuREVKOG9wUU1SU3doQXRJdWtTcHFBand0QVhjdHlZWjFpVllHQnpsVWF6UHdRWk1iMWg4ZXclM0QlM0Q; _uetvid=e632658002a511f2bcd7c747debc6a38|17k02rz|1798456443457|3|1|bat.bing.com/p/insights/c/j; RT="z=1&dm=diesel.com&si=6404cf0d-1ef1-45d2-b7f3-4a105f43e6ea&ss=my76iy1v&sl=1&tt=crn&bcn=%2F%2Face8e13f.akstat.io%2F&ld=crs"; lastRskxRun=1798456451138; GlobalE_Analytics=%7B%22merchantId%22%3A1389%2C%22shopperCountryCode%22%3A%22US%22%2C%22cdn%22%3A%22https%3A%2F%2Fwebservices.global-e.com%2F%22%2C%22clientId%22%3A%22abf3f619-97f8-4b36-b72f-0b5148a3a9ca%22%2C%22sessionId%22%3A%229119e164-9914-4eb5-ab0c-fbf07c36ead3%22%2C%22sessionIdExpiry%22%3A1798458251149%2C%22configurations%22%3A%7B%7D%2C%22featureToggles%22%3A%7B%22FT_3DA%22%3Afalse%2C%22FT_3DA_UTM_SOURCE_LIST%22%3A%5B%22borderfree%22%5D%2C%22FT_3DA_STORAGE_LIFETIME%22%3A4320%2C%22FT_BF_GOOGLE_ADS%22%3Afalse%2C%22FT_BF_GOOGLE_ADS_LIFETIME%22%3A30%2C%22isOperatedByGlobalE%22%3Afalse%2C%22isPiiDataEnabled%22%3Atrue%2C%22isEventSendingDelayed%22%3Afalse%7D%2C%22lockBrowsingStartOnSessionId%22%3A%229119e164-9914-4eb5-ab0c-fbf07c36ead3%22%2C%22dataUpdatedAt%22%3A1798456451149%2C%22environment%22%3A%22PRODUCTION%22%7D; kampyleSessionPageCounter=4; inside-eu2=1595489039-7130672eabdf67e4c4a47b998fdee5532a0001b3fbe82d8668a67b08b77f7ed8-0-0; _cs_s=3.0.U.9.1798458272950; aa_cvpmc_n=%5B%5B%27Typed%2FBookmarked%27%2C%271798456491460%27%5D%5D; s_sq=diesel.prod%3D%2526pid%253Dus%25253Aman%25253Afeatures%25253Alatestarrivals%2526pidt%253D1%2526oid%253Dhttps%25253A%25252F%25252Fdiesel.com%25252Fen-us%25252Fjackets%25252Fj-five-wrd-akad-black%25252FA219810AKAD9XX.html%2526ot%253DA; utag_main=v_id:01a2bc1a951a0023214a1580c9ca0506f0033067007e8$_sn:1$_ss:0$_st:1798458291469$dc_visit:1$vapi_domain:diesel.com$ses_id:1798452188443%3Bexp-session$_pn:7%3Bexp-session$adobe_mcid:48706648519310916011232905824442995496%3Bexp-session$aa_vid:%3Bexp-session$dc_event:8%3Bexp-session$dc_region:ap-east-1%3Bexp-session',
    'pragma': 'no-cache',
    'priority': 'u=0, i',
    'referer': 'https://diesel.com/en-us/man/shop-man-latest-arrivals/',
    'sec-ch-ua': '"Google Chrome";v="159", "Not/A)Brand";v="8", "Chromium";v="159"',
    'sec-ch-ua-mobile': '?0',
    'sec-ch-ua-platform': '"Windows"',
    'sec-fetch-dest': 'document',
    'sec-fetch-mode': 'navigate',
    'sec-fetch-site': 'same-origin',
    'sec-fetch-user': '?1',
    'upgrade-insecure-requests': '1',
    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36',
}


def Requests(url):
    response=None
    try:
        response = requests.get(
        url,
        cookies=cookies,
        headers=headers,
        )
    except:
        print("no response !")
    return response

def extract_json_by_type(selector, schema_type) -> dict:
    """Find and return the first application/ld+json block matching @type == schema_type."""
    scripts = selector.xpath('//script[@type="application/ld+json"]/text()').getall()

    for script in scripts:
        try:
            data = json.loads(script.strip())
        except json.JSONDecodeError:
            continue

        if isinstance(data, dict) and data.get("@type") == schema_type:
            return data

    return None


def extract_size_chart(size_chart_url) -> dict:
    """Fetch size chart JSON API and parse product, body, and conversion tables."""
    if not size_chart_url:
        return None

    # Size chart endpoint JSON return karta hai jiske "content" key me HTML hota hai
    response = Requests(size_chart_url)
    if not response or response.status_code != 200:
        return None
    
    content_html = response.json().get("content", "")
    # with open("size_html.html","w") as f:
    #     f.write(content_html)
    if not content_html:
        return None

    chart_sel = Selector(text=content_html)
    size_chart = {}

    # 1. Product measurements: dropdown se size code (e.g. 44) -> label (e.g. XS) map karo
    size_map = {}
    for opt in chart_sel.xpath('//select[@id="measuring-guide-select-size"]/option'):
        val = opt.attrib.get("value", "").replace("size_", "")
        label = opt.xpath("normalize-space(.)").get()
        if val and label:
            size_map[val] = label

    # 1. Product measurements: har size ke liye cm aur in alag-alag extract karo
    product_cm = {}
    product_in = {}
    for table_div in chart_sel.xpath('//div[@id="fitguide-content-01"]//div[@data-size]'):
        size_code = table_div.attrib.get("data-size", "")
        size_label = size_map.get(size_code, size_code)
        rows_cm = {}
        rows_in = {}
        for tr in table_div.xpath(".//table//tr"):
            label = tr.xpath("normalize-space(./td[1])").get()
            val_cm = tr.xpath('normalize-space(./td[2]//span[contains(@class, "js-cm")])').get()
            val_in = tr.xpath('normalize-space(./td[2]//span[contains(@class, "js-in")])').get()
            if label:
                if val_cm:
                    rows_cm[label] = val_cm
                if val_in:
                    rows_in[label] = val_in
        if rows_cm:
            product_cm[size_label] = rows_cm
        if rows_in:
            product_in[size_label] = rows_in
    if product_cm or product_in:
        size_chart["product_measurements"] = {"cm": product_cm, "in": product_in}

    # 2. Body measurements: cm aur in alag-alag extract karo
    body_table = chart_sel.xpath('//div[@id="fitguide-content-02"]//table')
    if body_table:
        trs = body_table.xpath(".//tr")
        if trs:
            headers = [c.xpath("normalize-space(.)").get() or "Size" for c in trs[0].xpath("./th|./td")]
            body_cm = []
            body_in = []
            for tr in trs[1:]:
                size_val = tr.xpath("normalize-space(./td[1])").get()
                value_tds = tr.xpath("./td[position() > 1]")
                cm_vals = [size_val] + [td.xpath('normalize-space(.//span[contains(@class, "js-cm")])').get() for td in value_tds]
                in_vals = [size_val] + [td.xpath('normalize-space(.//span[contains(@class, "js-in")])').get() for td in value_tds]
                if len(cm_vals) == len(headers):
                    body_cm.append(dict(zip(headers, cm_vals)))
                if len(in_vals) == len(headers):
                    body_in.append(dict(zip(headers, in_vals)))
            if body_cm or body_in:
                size_chart["body_measurements"] = {"cm": body_cm, "in": body_in}

    # 3. Size conversion table (rowspan handle karke)
    conv_table = chart_sel.xpath('//div[@id="fitguide-content-03"]//table')
    if conv_table:
        trs = conv_table.xpath(".//tr")
        if trs:
            headers = [c.xpath("normalize-space(.)").get() or "Size" for c in trs[0].xpath("./th|./td")]
            conv_rows = []
            active_rowspans = {}  # col_idx -> (remaining_rows, value)
            for tr in trs[1:]:
                cells_iter = iter(tr.xpath("./th|./td"))
                row_vals = []
                for col_idx in range(len(headers)):
                    if col_idx in active_rowspans:
                        rem, val = active_rowspans[col_idx]
                        row_vals.append(val)
                        if rem > 1:
                            active_rowspans[col_idx] = (rem - 1, val)
                        else:
                            del active_rowspans[col_idx]
                    else:
                        cell = next(cells_iter, None)
                        if cell is None:
                            row_vals.append("")
                            continue
                        val = cell.xpath("normalize-space(.)").get()
                        rowspan = int(cell.attrib.get("rowspan", 1))
                        if rowspan > 1:
                            active_rowspans[col_idx] = (rowspan - 1, val)
                        row_vals.append(val)
                if any(row_vals):
                    conv_rows.append(dict(zip(headers, row_vals)))
            if conv_rows:
                size_chart["size_conversion"] = conv_rows

    return size_chart


def main() -> dict:
    try:
        # res=Requests('https://diesel.com/en-us/jackets/j-five-wrd-akad-black/A219810AKAD9XX.html')
        # res=Requests('https://diesel.com/en-us/crossbody-bags/1dr-dome-crossbody-multicolor/X10369P9473HB753.html')
        # res=Requests('https://diesel.com/en-us/small-wallets/d-envelop-tri-fold-coin-xs-ii-blue/X10839P1003T6193.html')
        # assert res.status_code == 200,"response is not 200 !!"
        with open("html_response.html", "r", encoding="utf-8") as f:
            res = f.read()

        selector = Selector(text=res)

        # --- 1. Product JSON-LD se basic product details ---
        product_data = extract_json_by_type(selector, "Product")
        if not product_data:
            print("Product JSON not found!")
            return

        name = product_data.get("name")
        sku = product_data.get("sku")
        brand_data = product_data.get("brand", {})
        brand = brand_data.get("name") if isinstance(brand_data, dict) else brand_data

        # Offers dict (ya list ho to first item) se price, currency, url, availability
        offers = product_data.get("offers", {})
        if isinstance(offers, list):
            offers = offers[0] if offers else {}

        url = product_data.get("url") or offers.get("url")
        currency = offers.get("priceCurrency")
        price = offers.get("price")
        availability = offers.get("availability", "")
        is_available = "instock" in availability.lower()
        images = product_data.get("image", [])

        # --- 2. BreadcrumbList JSON-LD se navigation breadcrumbs (name + link) ---
        breadcrumb_data = extract_json_by_type(selector, "BreadcrumbList")
        breadcrumbs = []
        if breadcrumb_data:
            for entry in breadcrumb_data.get("itemListElement", []):
                item = entry.get("item", {})
                if isinstance(item, dict):
                    breadcrumbs.append({
                        "name": item.get("name"),
                        "link": item.get("@id") or item.get("url"),
                    })

        # --- 3. Product variants (type + unique values list) ---
        variant_groups = {}
        for el in selector.xpath('//*[@data-attr-variation]'):
            variation = el.xpath('./@data-attr-variation').get()
            display_value = el.xpath('./@data-attr-display-value').get()# or el.xpath('./@data-value-label').get()
            if variation and display_value:
                values = variant_groups.setdefault(variation, [])
                if display_value not in values:
                    values.append(display_value)

        variants = [{"type": k, "value": v} for k, v in variant_groups.items()]

        # --- 4. Size chart URL aur usse full size chart data ---
        size_chart_url = selector.xpath(
            '//button[@id="size-guide-panel" and contains(normalize-space(.), "Size chart")]/@data-href'
        ).get()
        size_chart = extract_size_chart(size_chart_url)

        # --- 5. Product details accordion (outer sections -> inner key/value subsections) ---
        product_details = []
        for group in selector.xpath('//div[@class="pdp_menu-details__container"]/div[contains(@class, "pdp_menu-details__group")]'):
            section_title = group.xpath('normalize-space(./h3//button)').get()
            # if not section_title:
            #     continue
            sub_sections = []
            for title_el in group.xpath('.//div[contains(@class, "ac-panel")]//*[contains(@class, "title")]'):
                sub_key = title_el.xpath('normalize-space(.)').get()
                parent = title_el.xpath('..')
                values = [t.strip() for t in parent.xpath('.//text()').getall() if t.strip()]
                if sub_key in values:
                    values.remove(sub_key)
                if sub_key:
                    sub_sections.append({"key": sub_key, "value": values})

            product_details.append({"key": section_title, "value": sub_sections})

        # print("Name:", name)
        # print("SKU:", sku)
        # print("Brand:", brand)
        # print("URL:", url)
        # print("Currency:", currency)
        # print("Price:", price)
        # print("Available:", is_available, f"({availability})")
        # print("Images:", images)
        # print("Breadcrumbs:", breadcrumbs)
        # print("Variants:", variants)
        # print("Size Chart URL:", size_chart_url)
        print("Size Chart:", json.dumps(size_chart, indent=2))
        # print("Product_Details:", json.dumps(product_details, indent=2, ensure_ascii=False))

    except Exception as e:
        print("[ERROR] :", e)

if __name__=="__main__":
    main()