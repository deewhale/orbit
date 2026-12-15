"""Build one channel-specific campaign. Review the exact public copy before rendering."""

from decision import encode, cite
from research import infer, domain, url
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from pathlib import Path
import csv, io, json, zipfile, base64, requests, re, subprocess, tempfile, math

BRIEF = """输入为品牌档案、主推机会和排名、研究发现、官网（第1页是目的页）以及退回意见。广告主永远是官网经营者。只做第一项机会，遵循已选渠道、目标、国家和语言，1到3组，按真实购买意图分组，勿凑数。产品名、标题、正文、图片短句、按钮、搜索词均使用当地广告语言。其余解释用中文。以顾客眼下在做的事切入，说清产品及能做什么。不得虚构对比、评级、承诺、价格、结果或使用条件，不能把客户的业务写成广告主的业务。按钮指向第1页，禁止假装直接完成官网后续动作。每一项功能须有该产品对应官网逐字依据。仅输出JSON：
{"label":"不超过38字符的产品名","language":"en 或目标语言代码","region":"具体投放区域","objective":"目标","schedule":"排期建议与开始前提，不编造日期","budgetReason":"如何结合经营数据决定预算，缺口需说明","stop":"具体停投条件及归因等待期","groups":[{"name":"组名","intent":"买家正在做什么、为何匹配","target":["搜索广告填同意图关键词，不带匹配符；Meta填可实施的受众设置"],"exclude":["否定词或Meta排除受众"],"headlines":["标题"],"descriptions":["描述"],"line":"图上产品短句，最多76字符","cta":"按钮，最多24字符","why":"为何采用这个卖点，避免哪些过度承诺"}]}
Google Search 组给5条独立标题（每条最多30单位）和3条独立描述（每条最多90单位），中日韩按双宽计，词组匹配，至少3个关键词。Meta 每组给一个最多38字符标题、一条最多185字符正文。第一条标题和图片短句合起来需明确产品。图片要独立可读。若工具可制作表单、问卷、清单，每组另加 example 数组，用当地语言写一个真实使用场景的示意标题和3个具体问题，每项限42字符。明确是示例，不伪装官方截图。其他产品不给此项。避免把多个广告标题拼成一句话。避免 Explore / Discover 等空泛按钮。不得夹带网页序号；why用中文解释取舍，限80字，不重复证据。schedule、stop、budgetReason各限110字，写清限制和动作。地域仅写国家地区和语言。objective只写谁完成什么行为，限36字，不重复受众设置、追踪或排期。schedule只写投放时段和周期，stop只写暂停条件和观察窗口。budgetReason只解释输入金额如何分配，缺数留空。各限60字。禁用内部页码、过程解释、泛泛的形容词或营销套话。"""
CHECK = """输入是业务档案、实际目的页及其他官网原文、拟发布广告。逐组逐句审查标题、描述、按钮、图片、目标客户、排除词、产品、地域和语言。检查示例、搭配和惯用表达，拒绝生硬直译和错误广告主、替客户招揽业务、跨套餐或跨产品承诺、无依据的保证、标题不自然、翻译混杂、错误价格、把模板或用户操作当自带功能、目的页不支持CTA、否定词挡住目标词。合理场景不要求逐字相同。只返回JSON {"problems":["需重写的具体项，没问题为空数组"],"groups":[[{"page":1,"quote":"官网连续逐字原文6-180字符","claim":"具体支持哪句广告，中文"}]]}。groups与输入组数一致，每组给出覆盖所有具体承诺的独立证据，至少两段，一段来自目的页。仅核对消费者将看见的产品事实，不将用户提供的目标当产品能力。"""


def numbers(raw):
    if not isinstance(raw, dict):
        raise ValueError("请输入预算条件")
    currency = str(raw.get("currency", "USD"))
    if currency not in ("USD", "GBP", "EUR", "CNY", "CAD", "AUD", "HKD", "JPY"):
        raise ValueError("请输入可选币种")
    out = {"currency": currency}
    for k in ("cap", "days", "cpa", "cpc", "rate"):
        v = raw.get(k)
        if v in (None, ""):
            continue
        x = float(v)
        if (
            not math.isfinite(x)
            or not 0 < x <= 1e10
            or k == "days"
            and (not x.is_integer() or x > 365)
            or k == "rate"
            and x > 100
        ):
            raise ValueError("请输入正数、有效转化率与 1 至 365 的整数天数")
        out[k] = x
    if out.get("cap") and out.get("days"):
        out["daily"] = math.floor(out["cap"] * 100 / out["days"]) / 100
    if out.get("cpc") and out.get("rate"):
        out["estimate"] = round(100 * out["cpc"] / out["rate"], 2)
    if out.get("cpc") and out.get("cpa"):
        out["needed"] = math.ceil(10000 * out["cpc"] / out["cpa"]) / 100
    return out


def tracked(link, channel, key, n):
    p = urlsplit(link)
    q = [
        (k, v)
        for k, v in parse_qsl(p.query, keep_blank_values=True)
        if not k.lower().startswith("utm_")
    ]
    search = channel == "Google Search"
    q.extend(
        dict(
            utm_source="google" if search else "meta",
            utm_medium="cpc" if search else "paid_social",
            utm_campaign="orbit_" + key[:10],
            utm_content="group_" + str(n),
        ).items()
    )
    return urlunsplit(p._replace(query=urlencode(q)))


def check_shape(x, search):
    def length(s):
        return sum(2 if ord(c) > 255 else 1 for c in s)

    for field, limit in {
        "objective": 48,
        "region": 40,
        "schedule": 85,
        "budgetReason": 85,
        "stop": 85,
    }.items():
        if len(x[field]) > limit or re.search(r"第\s*\d+\s*页", x[field]):
            raise ValueError(
                field + "去除内部页码，仅写该项内容，限" + str(limit) + "字"
            )
    if not 1 <= len(x["groups"]) <= 3:
        raise ValueError("分组数量")
    for g in x["groups"]:
        for k, count, limit in [
            ("headlines", 5 if search else 1, 30 if search else 38),
            ("descriptions", 3 if search else 1, 90 if search else 185),
            ("target", 3 if search else 1, 120),
            ("exclude", 1, 120),
        ]:
            values = g[k]
            if (
                not isinstance(values, list)
                or len(set(values)) < count
                or any(
                    not v.strip() or (length(v) if search else len(v)) > limit
                    for v in values
                )
            ):
                raise ValueError(k + " 的数量、重复或长度不符合要求")
        example = g.get("example")
        if example and (
            not isinstance(example, list)
            or len(example) != 4
            or any(not isinstance(t, str) or not 1 <= len(t) <= 42 for t in example)
        ):
            raise ValueError("图片示例需为标题和三个短问题")
        if not 1 <= len(g["line"]) <= 76 or not 1 <= len(g["cta"]) <= 24:
            raise ValueError("图片文字或按钮过长")
        if str(x["language"]).lower().startswith("en") and re.search(
            "[一-龥]",
            encode(
                [
                    x["label"],
                    example,
                    g["line"],
                    g["cta"],
                    g["headlines"],
                    g["descriptions"],
                ]
            ),
        ):
            raise ValueError("英文文案出现中文")


BRIEF += """
首选机会与选定URL决定唯一主张。第1页为实际入口，CTA必须对应该页能做的下一步。广告标题和首条描述具体说明顾客要完成的任务。不得把备选方向混入组内。omit中的所有争议内容不得写入标题、图片、描述、按钮或示例。attachmentConflict为真时不提文件、附件或上传功能。描述直接写给客户，不出现教人点击某个按钮的操作说明。若存在价格冲突，任何对外文字不写金额、促销、折扣或库存保证。无客户指定天数时schedule填空字符串，勿虚构时段、观察天数、样本和成本。无明确数据时stop只写由业务中断或费用上限触发的客观条件。"""


def compose(brand, a, docs, budget, key, progress):
    pages = [
        [i, d["url"], d["text"][: 9000 if i == 1 else 2300]]
        for i, d in enumerate(docs, 1)
        if d["kind"] == "官网"
    ]
    search = a["channel"] == "Google Search"
    feedback = []
    for _ in range(2):
        progress("按购买意图编排广告组，撰写" + a["channel"] + "文案")
        x = infer(BRIEF + encode([brand, a, budget, pages, feedback]))
        try:
            x["schedule"] = (
                (str(int(budget["days"])) + " 天") if budget.get("days") else ""
            )
            check_shape(x, search)
            if a.get("attachmentConflict"):
                for g in x["groups"]:
                    ad = encode(
                        [
                            x["label"],
                            g["headlines"],
                            g["descriptions"],
                            g["line"],
                            g["cta"],
                            g.get("example"),
                        ]
                    )
                    if re.search(
                        r"uploads?|attachments?|\d+\s*[mg]b|附件|上传", ad, re.I
                    ):
                        raise ValueError("附件条件冲突，移除上传及容量承诺")
            if a.get("priceConflict"):
                for g in x["groups"]:
                    ad = encode(
                        [
                            x["label"],
                            g["headlines"],
                            g["descriptions"],
                            g["line"],
                            g["cta"],
                            g.get("example"),
                        ]
                    )
                    if re.search(
                        r"[$£€¥]|\b(?:USD|GBP|EUR|sale|discount|off|save|limited stock)\b|\d+%|折扣|促销|现货",
                        ad,
                        re.I,
                    ):
                        raise ValueError("价格冲突，移除所有金额与优惠")
            if re.search(r"\d+\s*(天|周|小时|日|个月)", x["stop"]):
                raise ValueError("停投条件不得虚构时间门槛")
            progress("逐组核对广告主、产品承诺、目标语言和实际到达页面")
            review = infer(
                CHECK
                + " 同时核对首选机会、产品型号、落地页实际入口以及与竞品可比性，禁止将次选做成主推。"
                + encode(
                    [
                        brand,
                        a["opportunities"][0],
                        a["destination"],
                        a.get("omit", []),
                        pages,
                        x,
                    ]
                )
            )
            if review["problems"]:
                feedback = review["problems"]
                continue
            if len(review["groups"]) != len(x["groups"]):
                raise ValueError("缺少分组依据")
            for i, g in enumerate(x["groups"], 1):
                refs = []
                for r in review["groups"][i - 1]:
                    c = cite(docs, r)
                    if not c or c["kind"] != "官网":
                        raise ValueError("引文与官网原文不符")
                    refs.append(dict(c, claim=r["claim"]))
                if len(set(r["quote"] for r in refs)) < 2 or not any(
                    r["url"] == docs[0]["url"] for r in refs
                ):
                    raise ValueError("需有两条不同的产品依据，含目的页")
                g.update(
                    refs=refs,
                    url=tracked(docs[0]["url"], a["channel"], key, i),
                    match="词组匹配" if search else "受众定向",
                    image=f"group-{i}.png",
                )
            break
        except (ValueError, KeyError, TypeError, AttributeError) as err:
            feedback = [str(err)]
    else:
        raise ValueError("广告文案未通过核对，已停止导出。" + str(feedback)[:260])
    blockers = []
    if a["mode"] != "候选":
        blockers.append(a["block"])
    if not budget.get("daily"):
        blockers.append("尚无可用日预算，需确认总额和天数。")
    if not budget.get("cpa"):
        blockers.append("需确认目标事件的成本上限。")
    if (
        budget.get("estimate", 0) > budget.get("cpa", math.inf)
        or budget.get("needed", 0) > 100
    ):
        blockers.append("按输入条件无法达到目标成本，请先调整获客条件。")
    x.update(
        channel=a["channel"],
        pin="",
        budget=budget,
        event=a["event"],
        trigger=a["trigger"],
        blockers=blockers,
    )
    return x


def photo(d):
    try:
        if not d.get("image") or domain(d["image"]) != domain(d["url"]):
            return ""
        with requests.get(
            d["image"], stream=True, timeout=10, allow_redirects=False
        ) as r:
            mime = r.headers.get("content-type", "").split(";")[0]
            if r.status_code != 200 or mime not in (
                "image/jpeg",
                "image/png",
                "image/webp",
            ):
                return ""
            buf = bytearray()
            for b in r.iter_content(32768):
                buf.extend(b)
                if len(buf) > 6000000:
                    return ""
            return "data:" + mime + ";base64," + base64.b64encode(buf).decode()
    except Exception:
        return ""


def package(job, d, progress):
    progress("排版图片、承接页和可离线审阅的活动包")
    x = job["campaign"]
    brand = job["profile"]["items"]["经营者"]["text"]
    b = dict(
        brand=brand,
        product=x["label"],
        palette=job["audit"].get("palette", "ink"),
        photo=photo(d) if "/products/" in d["url"] else "",
        groups=x["groups"],
    )
    files = {}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "input.json").write_text(encode(b))
        subprocess.run(["node", "render.cjs", tmp], timeout=125, check=True)
        for g in x["groups"]:
            for name in (g["image"], g["image"].replace(".png", ".html")):
                files[name] = (root / name).read_bytes()
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(
        [
            "渠道",
            "地区",
            "广告组",
            "匹配",
            "定向",
            "排除",
            "标题",
            "描述",
            "按钮",
            "最终网址",
            "固定位置",
            "转化事件",
            "触发",
            "活动日预算上限",
            "币种",
            "排期",
            "图片",
            "可选承接页",
        ]
    )
    for g in x["groups"]:
        row = [
            x["channel"],
            x["region"],
            g["name"],
            g["match"],
            *[
                " | ".join(g[k])
                for k in ("target", "exclude", "headlines", "descriptions")
            ],
            g["cta"],
            g["url"],
            x["pin"],
            x["event"],
            x["trigger"],
            str(x["budget"].get("daily", "")),
            x["budget"]["currency"],
            x["schedule"],
            g["image"],
            g["image"].replace(".png", ".html"),
        ]
        w.writerow(
            ["'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s for s in row]
        )
    files["campaign.csv"] = buf.getvalue().encode("utf-8-sig")
    record = {k: job[k] for k in ("site", "profile", "audit", "campaign")}
    files["campaign.json"] = json.dumps(record, ensure_ascii=False, indent=2).encode()
    html = (
        Path("index.html")
        .read_text()
        .replace("/*RECORD*/ null", encode(record).replace("<", "\\u003c"))
    )
    files["index.html"] = html.encode()
    return files


def archive(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, data)
    return out.getvalue()
