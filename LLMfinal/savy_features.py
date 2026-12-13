from datetime import date, timedelta
import re

COMMON = {"published": "공지 날짜", "price": "가격(원)", "price_kind": "가격 종류(정가·할인가·티켓가)"}
FIELDS = {
    "음악 기록": {"track": "곡명", "artist": "가수"},
    "공연·전시": {"performers": "출연진", "booking": "예매일", "event_start":"공연 시작일", "event_end":"공연 종료일"},
    "맛집·카페": {"restaurant_name": "가게 이름", "restaurant_address": "가게 주소", "restaurant_list": "캡처 속 맛집 (쉼표로 구분)", "menu": "메뉴"},
    "쇼핑": {"merchant": "쇼핑몰·판매처", "brand": "브랜드", "color": "색상", "material": "소재"},
    "디자인 참고": {"style": "스타일", "color": "색상", "material": "소재", "layout": "구성"},
    "문장·기록": {"quote": "문장", "source": "출처", "written": "작성일"},
}

def fields(category):
    return {**FIELDS.get(category, {}), **COMMON}

def clean_value(key, value):
    if not isinstance(value, str) or not value.strip():
        return ""
    value = value.strip()[:300]
    if key in {"booking", "published", "written", "event_start", "event_end"}:
        try:
            return date.fromisoformat(value).isoformat()
        except ValueError:
            return ""
    if key == "merchant" and re.fullmatch(r"자체\s*제작관|비슷한\s*상품|브랜드관|쿠폰|구매하기", value):
        return ""
    if key == "price":
        return value if re.fullmatch(r"[0-9]{1,9}", value) and int(value) > 0 else ""
    if key == "price_kind":
        return value if value in {"정가", "할인가", "티켓가", "표시가"} else ""
    return value

def extracted_fields(extra, category):
    raw = extra.get("structured")
    if not isinstance(raw, dict):
        return {}
    result = {}
    for key in fields(category):
        entry = raw.get(key)
        if not isinstance(entry, dict):
            continue
        value = clean_value(key, entry.get("value"))
        evidence = entry.get("evidence")
        if value and isinstance(evidence, str) and evidence.strip():
            result[key] = {"value": value, "evidence": evidence.strip()[:250], "source": "visual"}
    return result

def discovery(items, today):
    ranked = []
    for item in items:
        activity = item.get("activity", {})
        if activity.get("hidden") or activity.get("snooze", "") > today.isoformat():
            continue
        booking = item.get("structured", {}).get("booking", {}).get("value")
        for value, label in ((booking, "예매일"), (item.get("start"), "시작일"), (item.get("end"), "종료일")):
            if value and (label == "예매일" or not item.get("schedule_note")):
                days = (date.fromisoformat(value) - today).days
                if 0 <= days <= 7:
                    ranked.append((days, item, label + ("이 오늘이에요" if not days else f"까지 {days}일 남았어요")))
                    break
        else:
            seen = activity.get("last_viewed") or item.get("created", "")[:10]
            if seen and (today - date.fromisoformat(seen)).days >= 30:
                ranked.append((10, item, "30일 이상 다시 열지 않은 캡처"))
    return [{**item, "reason": reason} for _, item, reason in sorted(ranked, key=lambda x: x[0])[:3]]

PROMO_TYPO = re.compile(r"직(?:잭|책|결|젝)[! ]*[팟팧팡팥]")
FESTIVAL_TITLE = re.compile(r"페스티벌|페스티발|festival", re.I)
BOOK_SALE = re.compile(r"(?:\d[\d,]*\s*원)[^\n]*|구매하기|장바구니")

def unreliable_event_title(title):
    return bool(re.search(r"\.(?:zip|jpg|jpeg|png|pdf)\b|blog\.naver|today.s postin|제목 없는 캡처",title,re.I))


def clean_title(title):
    title = title.strip()
    return re.sub(r"^\d{1,2}\.(?:\s+)(?=[^\d\s])", "", title)


def enrich_capture(item):
    if item.get("category") == "음악":
        item["category"] = "음악 기록"
    if "음악" in (item.get("secondary_categories") or []):
        item["secondary_categories"] = ["음악 기록" if label == "음악" else label for label in item["secondary_categories"]]
    text = item.get("text", "")
    title = item.get("title", "")
    item["title"] = PROMO_TYPO.sub("직잭팟", clean_title(title))
    if not item.get("reviewed"):
        category = item["category"]
        secondary = item.get("secondary_categories") or []
        tags = {tag.strip().casefold() for tag in (item.get("tags") or "").split(",")}
        music = tags & {"음악 영상", "음악 재생 화면", "뮤직비디오", "노래 커버", "노래 커버 영상"}
        if category in {"책·콘텐츠", "기타"} and (music or {"음악", "커버 영상"} <= tags):
            item.update(category="음악 기록", start=None, end=None, timed=False, schedule_note="")
            item["secondary_categories"] = [label for label in secondary if label != "음악 기록"]
        wrapping = re.search(r"선물\s*포장|gift[ -]+wrapp(?:ing|ed)", f"{title} {item.get('tags', '')}", re.I)
        sale = re.search(r"구매하기|장바구니|\d[\d,]*\s*원", text)
        if item["category"] == "기타" and wrapping and not sale:
            item["category"] = "디자인 참고"
            item["secondary_categories"] = [label for label in secondary if label != "디자인 참고"]
            item.update(start=None, end=None, timed=False, schedule_note="")
        elif category == "책·콘텐츠" and BOOK_SALE.search(text) and re.search(r"저\s*$|출판|도서|미리보기|ISBN", text, re.M):
            item["secondary_categories"] = ["쇼핑"]
        elif category == "디자인 참고" and FESTIVAL_TITLE.search(title) and re.search(r"(?:\d{1,2}[./]\s*\d{1,2}|\d월|공연\s*일시)", text) and re.search(r"장소|문화공간|공연장|홀\b|잔디|라인업", text):
            item["category"] = "공연·전시"
            item["secondary_categories"] = [x for x in secondary if x != "공연·전시"][:1]
        if item["category"] == "공연·전시":
            events = calendar_events(title, text)
            if events and not item.get("events"):
                item["events"] = events
    if "공연·전시" == item["category"]:
        data = item.get("structured") or {}
        start = data.get("event_start", {}).get("value")
        end = data.get("event_end", {}).get("value")
        if start and (not end or end >= start) and not item.get("reviewed") and not item.get("start"):
            item.update(start=start,end=end or start,schedule_note="",timed=True)
    if item["category"] == "공연·전시" and not item.get("reviewed") and unreliable_event_title(item["title"]):
        item["title"] = "공연명 확인 필요"
        warning = "포스터에서 공연명을 확인해 입력해 주세요."
        if warning not in (item.get("warnings") or []):
            item["warnings"] = [*(item.get("warnings") or []), warning]
    if item["category"] == "맛집·카페" and not item.get("reviewed"):
        data = item.setdefault("structured", {})
        if "restaurant_name" not in data:
            lines = [line.strip() for line in text.splitlines() if line.strip()]
            for name, detail in zip(lines[:8], lines[1:9]):
                if (re.fullmatch(r"[가-힣A-Za-z0-9][가-힣A-Za-z0-9 &·’'-]{1,39}", name)
                        and re.match(r"(?:중식당|한식|일식당|양식|닭요리|생선회|카페|베이커리|피자|음식점|육류)[^\n]*리뷰", detail)
                        and "길찾기" in text):
                    data["restaurant_name"] = {"value": name, "source": "ocr", "evidence": name}
                    break
    normalize_shopping(item)


def visual_events(extra):
    rows = extra.get("events")
    if not isinstance(rows, list):
        return []
    events = []
    for row in rows[:20]:
        if not isinstance(row, dict):
            continue
        title, proof = row.get("title"), row.get("evidence")
        start = clean_value("event_start", row.get("start"))
        end = clean_value("event_end", row.get("end"))
        if not isinstance(title, str) or not title.strip() or not isinstance(proof,str) or not proof.strip():
            continue
        if end and (not start or end < start):
            end = ""
        place = row.get("place")
        event = {"title":title.strip()[:120], "start":start,"end":end or start,
                 "place":place.strip()[:100] if isinstance(place,str) else "", "evidence":proof.strip()[:200]}
        if event not in events:
            events.append(event)
    return events if len(events) > 1 else []


def calendar_events(title, text):
    month = re.search(r"(20\d{2})년\s*(\d{1,2})월", title + "\n" + text)
    if not month or not re.search(r"캘린더|calendar|인디력|공연\s*일정", title + "\n" + text, re.I):
        return []
    year, m = map(int, month.groups())
    weekday = "Mon|Tue|Wed|Thu|Fri|Sat|Sun"
    day = rf"(\d{{1,2}})\s*\(({weekday})\)"
    pattern = re.compile(rf"(?im)^[ \t]*{day}(?:\s*[-–~]\s*{day})?[ \t]*\n([^\n]+)\n(?:[^\n@]+\n)?@([^\n]+)")
    result = []
    for match in pattern.finditer(text):
        try:
            start = date(year,m,int(match[1]))
            end = date(year,m,int(match[3] or match[1]))
        except ValueError:
            continue
        days = weekday.lower().split("|")
        if start > end or days[start.weekday()] != match[2].lower() or (match[4] and days[end.weekday()] != match[4].lower()):
            continue
        result.append({"title": match[5].strip(), "place": match[6].strip(),
                       "start":start.isoformat(), "end":end.isoformat()})
    return result


def shopping_merchant(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    ignored = re.compile(r"자체\s*제작관|비슷한|상품|구매|배송|쿠폰|리뷰|선물|공유|적립|최저가|받기|브랜드관|추천|상세|장바구니|오들출밥|오늘출발|직잭팟|직책팧|직결!팟|직결!팧")
    pattern = r"[가-힣][가-힣A-Za-z ]{1,15}|[A-Za-z][A-Za-z0-9 &.-]{1,20}"
    for i, line in enumerate(lines):
        if "비슷한 상품" in line:
            for nearby in lines[i+1:i+3]:
                name = nearby.rstrip(" 〉›>❯")
                if re.fullmatch(pattern,name) and not ignored.search(name):
                    return {"value": name, "evidence": nearby, "source": "ocr"}
    names = [line.rstrip(" 〉›>❯") for line in lines if line.endswith(("〉","›",">","❯"))]
    names = list(dict.fromkeys(n for n in names if re.fullmatch(pattern,n) and not ignored.search(n)))
    if len(names) == 1:
        return {"value": names[0], "evidence": names[0], "source": "ocr"}
    return None


def normalize_shopping(item):
    if item.get("category") != "쇼핑":
        return
    data = item.setdefault("structured", {}) or {}
    item["structured"] = data
    merchant = data.get("merchant")
    if merchant and merchant.get("source") != "manual" and PROMO_TYPO.fullmatch(merchant.get("value", "")):
        data.pop("merchant", None)
        merchant = None
    if not merchant:
        candidate = shopping_merchant(item.get("text", ""))
        if candidate:
            data["merchant"] = candidate
    if not item.get("reviewed") or re.fullmatch(r"자체\s*제작관|비슷한\s*상품", item.get("place", "") or ""):
        item["place"] = ""
    if "price" not in data:
        price, kind = shopping_price(item.get("text", ""))
        if price:
            data["price"] = {"value":str(price),"source":"ocr"}
            data.setdefault("price_kind", {"value":kind,"source":"ocr"})


def notice_stage(record):
    title, text = record.get("title", ""), record.get("text", "")
    match = re.search(r"(?<!\d)([1-9])\s*차\s*(?:라인업|line[ -]?up)", title + "\n" + text, re.I)
    return f"{match[1]}차 라인업" if match else ""


def shopping_price(text):
    emphasized, ordinary = [], []
    for line in text.splitlines():
        if re.search(r"배송비|적립|마일리지|포인트|카드|할인\s*금액|최대|비싸져|할인\s*혜택", line):
            continue
        for match in re.finditer(r"(?<![\d,])([1-9]\d{0,2}(?:,\d{3})+|[1-9]\d{3,8})\s*원", line):
            prefix = line[:match.start()].strip()
            value = int(match[1].replace(",", ""))
            if re.search(r"쿠폰\s*적용가|할인가|\d\s*(?:%|/0)\s*$", prefix):
                emphasized.append((value, "할인가"))
            elif not prefix or re.search(r"정가|판매가|가격", prefix):
                ordinary.append((value, "정가" if "정가" in prefix else "표시가"))
    if emphasized:
        return min(emphasized)
    if ordinary:
        # Closely spaced displayed values may include regular and discounted prices.
        top = max(value for value,_ in ordinary)
        return min((value,kind) for value,kind in ordinary if value * 3 >= top)
    return None, None


def collection_result(question, items, today):
    names = {"공연": "공연·전시", "전시": "공연·전시", "페스티벌": "공연·전시",
             "상품": "쇼핑", "니트": "쇼핑", "쇼핑": "쇼핑", "맛집": "맛집·카페", "식당": "맛집·카페", "카페": "맛집·카페", "디자인": "디자인 참고"}
    category = next((value for term, value in names.items() if term in question), "")
    if not category:
        return None
    limit = re.search(r"([0-9][0-9,]*)\s*(만)?\s*원\s*(이하|미만|이상|초과|까지|넘는|아래|이내)", question)
    cheapest = bool(re.search("최저가|가장 저렴|제일 저렴|가장 싼", question))
    next_month = "다음 달" in question or "다음달" in question
    date_order = "날짜순" in question
    earliest = category == "공연·전시" and bool(re.search(r"(?:가장|제일)\s*(?:빠른|가까운)|(?:다음|다가오는|곧\s*예정된)\s*(?:공연|전시)", question))
    start_day = end_day = None
    if category == "공연·전시":
        if re.search(r"이번\s*주|다음\s*주", question):
            start_day = today - timedelta(days=today.weekday())
            if re.search(r"다음\s*주", question):
                start_day += timedelta(days=7)
            end_day = start_day + timedelta(days=6)
            if "주말" in question:
                start_day = end_day - timedelta(days=1)
        elif "오늘" in question or "내일" in question:
            start_day = end_day = today + timedelta(days=int("내일" in question))
    regions = re.findall(r"([가-힣]{2,12})\s*(?:에\s*있는|에서\s*열리는|지역의?|근처)", question)
    regions = [region for region in regions if region not in {"내가", "보관함", "우리집"}]
    restaurant_list = category == "맛집·카페" and bool(regions)
    table = "표로" in question
    pasta = category == "맛집·카페" and "파스타" in question
    if not (limit or cheapest or next_month or date_order or earliest or start_day or restaurant_list or table or pasta):
        return None
    rows, unknown = [], 0
    month = (today.replace(day=28) + timedelta(days=4)).strftime("%Y-%m")
    for item in items:
        if category not in {item["category"], *item.get("secondary_categories", [])}:
            continue
        terms = " ".join((item.get("title", ""), item.get("tags", ""), item.get("text", "")))
        data = item.get("structured", {})
        if "니트" in question and not re.search("니트|스웨터", terms):
            continue
        if pasta and "파스타" not in terms + data.get("menu", {}).get("value", ""):
            continue
        if regions and not any(region in (item.get("place") or "") for region in regions):
            continue
        if (earliest or start_day or next_month or date_order) and category == "공연·전시":
            events = item.get("events") or [item]
            for event in events:
                start = event.get("start")
                if not start:
                    unknown += 1
                elif (not earliest or start >= today.isoformat()) and (
                    not start_day or (start <= end_day.isoformat() and (event.get("end") or start) >= start_day.isoformat())
                ) and (not next_month or start[:7] == month):
                    rows.append(({**item, **event, "id": item["id"], "category": item["category"]}, None, None))
            continue
        start = item.get("start")
        if next_month and (not start or start[:7] != month):
            unknown += not start
            continue
        price = data.get("price", {}).get("value")
        kind = data.get("price_kind", {}).get("value")
        if limit or cheapest:
            if category == "쇼핑" and not price and data.get("price", {}).get("source") != "manual":
                price, kind = shopping_price(item.get("text", ""))
            expected = {"티켓가"} if category == "공연·전시" else {"정가", "할인가", "표시가"}
            if "할인가" in question and category == "쇼핑":
                expected = {"할인가"}
            if not price or kind not in expected:
                unknown += 1
                continue
            if limit:
                amount = int(limit[1].replace(",", "")) * (10000 if limit[2] else 1)
                price_value = int(price)
                matches = {"미만": price_value < amount, "이상": price_value >= amount,
                           "초과": price_value > amount, "넘는": price_value > amount}
                if not matches.get(limit[3], price_value <= amount):
                    continue
        rows.append((item, price, kind))
    if cheapest and rows:
        lowest = min(int(row[1]) for row in rows)
        rows = [row for row in rows if int(row[1]) == lowest]
    if earliest and rows:
        first = min(row[0]["start"] for row in rows)
        unique = {}
        for row in rows:
            event = row[0]
            if event["start"] == first:
                key = event_identity(event)[0] or event["title"]
                unique.setdefault(key, row)
        rows = list(unique.values())
    if next_month or date_order or start_day:
        rows.sort(key=lambda row: row[0].get("start") or "9999")
    def result_title(item):
        if item["category"] == "맛집·카페":
            return (item.get("structured") or {}).get("restaurant_name", {}).get("value") or item["title"]
        return item["title"]

    cells = [[result_title(item), item.get("start") or "확인 필요", item.get("end") or "확인 필요",
              item.get("place") or "확인 필요", f"{int(price):,}원 ({kind})" if price and kind else "확인 필요"]
             for item, price, kind in rows]
    return {"table": cells, "sources": [{"id": x["id"], "category": x["category"]} for x, _, _ in rows],
            "lines": [f"조건에 맞는 결과 {len(rows)}건 · 비교 정보 미확인 {unknown}건"], "mode": "local"}

def event_identity(record):
    title = record.get("title", "")
    folded = re.sub(r"[^a-z가-힣]", "", title.casefold())
    folded = folded.replace("countdownfantasy", "카운트다운판타지")
    folded = re.sub(r"(?:최종라인업|차라인업|라인업|lineup|티켓오픈|티켓예매|주년|상세정보|상세안내|공지사항).*", "", folded)
    years = tuple(dict.fromkeys(re.findall(r"20\d{2}", title)))
    if not years:
        years = tuple(dict.fromkeys(re.findall(r"20\d{2}", record.get("start") or "")))
    return folded, years


def same_event(left, right):
    l_name, l_years = event_identity(left)
    r_name, r_years = event_identity(right)
    if len(l_name) < 4 or l_name == "공연명확인필요" or l_name != r_name:
        return False
    if l_years and r_years and not set(l_years).intersection(r_years):
        return False
    l_place, r_place = (
        re.sub(r"[^\w]", "", (record.get("place") or "").casefold()).replace("kintex", "킨텍스")
        for record in (left, right)
    )
    return not (l_place and r_place and l_place not in r_place and r_place not in l_place)


def same_product(left, right):
    def identity(item):
        fields = item.get("structured") or {}
        name = re.sub(r"^\[made\]\s*", "", item.get("title", ""), flags=re.I)
        name = re.sub(r"[^\w]", "", name.casefold())
        merchant = fields.get("merchant", {}).get("value", "").strip()
        return name, "" if PROMO_TYPO.fullmatch(merchant) else merchant.casefold()

    name, seller = identity(left)
    other_name, other_seller = identity(right)
    return (len(name) >= 8 and name == other_name
            and (not seller or not other_seller or seller == other_seller))


def related(item, items):
    group = item.get("group")
    name = re.sub(r"[^\w]", "", item.get("title", "").casefold())
    members, candidates = [], []
    for other in items:
        if item["id"] == other["id"]:
            continue
        if group and other.get("group") == group:
            members.append(other)
        elif other["category"] == item["category"] and (
            same_event(item, other) if item["category"] == "공연·전시" else
            same_product(item, other) if item["category"] == "쇼핑" else
            len(name) >= 4 and re.sub(r"[^\w]", "", other.get("title", "").casefold()) == name
        ):
            candidates.append(other)
    return members, candidates

def lineup_changes(records):
    by_stage = {}
    for record in records:
        stage = notice_stage(record)
        if stage:
            by_stage.setdefault(stage, []).append(record)
    stages = sorted(by_stage, key=lambda stage: int(stage.split("차")[0]))
    entries = []
    for earlier, later in zip(stages, stages[1:]):
        # Multiple captures of the same stage require a clear choice of source.
        if len(by_stage[earlier]) != 1 or len(by_stage[later]) != 1:
            continue
        left,right = by_stage[earlier][0],by_stage[later][0]
        names = []
        for record in (left,right):
            field = (record.get("structured") or {}).get("performers") or {}
            raw = field.get("value", "")
            name_map = {}
            for value in re.split(r"[,;|\n]", raw):
                value = value.strip()
                if not value or re.search(r"확인 필요|미확인|일부|and more|외 다수", value, re.I):
                    continue
                key = re.sub(r"[^\w]|_", "", value.casefold())
                if key:
                    name_map.setdefault(key,value)
            names.append(name_map)
        field = f"{earlier} → {later} 출연진 비교"
        if not all(names):
            values = [{"id": record["id"], "value": f"{stage} 출연진 확인 필요"}
                      for record, stage, roster in zip((left,right),(earlier,later),names) if not roster]
        else:
            additions = [label for key,label in names[1].items() if key not in names[0]]
            values = [
                {"id": left["id"], "value": f"{earlier} 출연진 기준"},
                {"id": right["id"], "value": "이번 공지에서만 확인 · " + ", ".join(additions)
                 if additions else "비교한 출연진 목록에서 새로 확인된 이름 없음"}
            ]
        entries.append({"field": field, "values": values, "latest": None, "kind": "lineup"})
    return entries


def history(item, members):
    entries = []
    comparisons = [("place", "장소", ""), ("start", "시작일", ""), ("end", "종료일", ""),
                   ("booking", "예매일", "")]
    comparisons.extend(("price", kind + "(원)", kind) for kind in ("정가", "할인가", "티켓가"))
    for key, label, kind in comparisons:
        values = []
        for record in [item, *members]:
            data = record.get("structured", {})
            value = record.get(key) if key in {"place", "start", "end"} else data.get(key, {}).get("value")
            if value and (not kind or data.get("price_kind", {}).get("value") == kind):
                values.append({"id": record["id"], "value": value, "published": data.get("published", {}).get("value")})
        if len({x["value"] for x in values}) > 1:
            values.sort(key=lambda x: x["published"] or "", reverse=True)
            dates = [x["published"] for x in values]
            latest = values[0]["id"] if all(dates) and dates.count(dates[0]) == 1 else None
            entries.append({"field": label, "values": values, "latest": latest})
    if item["category"] == "공연·전시" and members:
        notices = [{"id": r["id"], "value": stage, "published": r.get("structured", {}).get("published", {}).get("value")}
                   for r in [item, *members] if (stage := notice_stage(r))]
        if len({notice["value"] for notice in notices}) > 1:
            notices.sort(key=lambda notice: int(notice["value"].split("차")[0]))
            entries.insert(0, {"field": "라인업 공개 차수", "values": notices, "latest": None, "kind": "notice"})
            entries[1:1] = lineup_changes([item, *members])
        shared = []
        for key, label in (("start", "공연 시작일"), ("end", "공연 종료일"), ("place", "장소")):
            values = {r.get(key) for r in [item, *members]}
            if len(values) == 1 and (value := next(iter(values))):
                if key != "end" or value != item.get("start"):
                    shared.append(f"{label} {value}")
        if shared:
            entries.append({"field": "공통 정보", "values": [{"id": item["id"], "value": " · ".join(shared)}], "latest": None, "kind": "common"})
    return entries
