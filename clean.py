"""Source-specific extraction rules for the Dec 2026 workshop export."""

import json
import re
import subprocess
from pathlib import Path

import fitz

PDF = Path("data/mlops-mena-knowledge-base-messy.pdf")
sections = {
    2: "1. About the community",
    3: "2. Statistics",
    4: "2. Statistics",
    5: "3. Team & leadership",
    7: "4. Content notes",
    8: "5. Academy",
    9: "6. Courses",
    10: "6. Courses & learning paths",
    11: "7. Roadmaps",
    12: "7. Roadmaps",
    13: "8. Live sessions",
    14: "9. YouTube channel",
    15: "10. Book Club & Paper Club",
    16: "11. FAQ",
    17: "12. Policies",
    18: "13. Services",
    19: "Appendix B. Updates",
}
digits = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
records = {}


def normalize(text):
    text = re.sub(r"[\u064b-\u065fـ\u200e\u200f]", "", text.lower())
    return " ".join(
        text.translate(digits).translate(str.maketrans("أإآى", "اااي")).split()
    )


def flatten(text):
    return " ".join(text.split())


def add(key, page, tags, en, ar, evidence, status="snapshot", date=None, section=None):
    # Store a single bilingual record per fact, even if the source repeats it.
    pages = [page] if isinstance(page, int) else page
    if key in records or not evidence:
        raise ValueError(key)
    records[key] = dict(
        id=key,
        section=section or sections[pages[0]],
        pages=pages,
        tags=normalize(tags),
        en=en,
        ar=ar,
        evidence=flatten(evidence),
        status=status,
        date=date,
    )


def match(page, pattern):
    result = re.search(pattern, pages[page], re.I)
    if not result:
        raise ValueError((page, pattern))
    return result[0]


def fact(key, page, pattern, tags, en, ar, **extra):
    evidence = match(page, pattern)
    add(
        key,
        page,
        tags,
        en.replace("{}", evidence),
        ar.replace("{}", evidence),
        evidence,
        **extra,
    )


def roadmaps():
    rows = []
    for n, top, bottom, boundaries in [
        (11, 115, 250, [200, 325, 450, 490]),
        (12, 50, 170, [200, 360, 470, 507]),
    ]:
        words = [w for w in doc[n - 1].get_text("words") if top <= w[1] < bottom]

        def column(w):
            return sum(w[0] >= cut for cut in boundaries)

        headers = [next(w[4] for w in words if column(w) == i) for i in range(5)]
        if "Res." in headers:
            headers[headers.index("Res.")] = "Resources"
        starts = [w[1] - 2 for w in words if column(w) == 3 and w[4].isdigit()]
        for start, end in zip(starts, starts[1:] + [bottom]):
            cells = {
                h: " ".join(
                    w[4] for w in words if start <= w[1] < end and column(w) == i
                )
                for i, h in enumerate(headers)
            }
            name = cells["Roadmap"].replace("AIF- C01", "AIF-C01")
            resources = cells["Resources"]
            if re.fullmatch("[٠-٩]+", resources):
                resources = resources[::-1].translate(digits)
            count, phases = int(resources), int(cells["Phases"])
            time = cells["Time"].removesuffix(" Beginner")
            if name.startswith("DevOps"):
                # Arabic columns are visually reversed in plain text.
                nums = re.findall(r"[٠-٩]+", time)
                hours = sorted(
                    int(k[::-1].translate(digits)) for k in nums if len(k) == 2
                )
                months = sorted(int(k) for k in nums if len(k) == 1)
                time = f"{months[0]}–{months[1]} months, {hours[0]}–{hours[1]} h/week"
            time = (
                time.replace("wks", "weeks")
                .replace("hrs/week", "h/week")
                .replace("h/wk", "h/week")
            )
            time = re.sub(r"h/w\b", "h/week", time)
            rows.append((name, count))
            add(
                "path-" + name.split()[0].lower(),
                n,
                name + " roadmap duration phases resources مدة مراحل مصادر",
                f"{name} has {phases} phases and {count} resources. Schedule: {time}.",
                f"مسار {name} فيه {phases} مراحل و{count} مصدر. الخطة الزمنية {time}.",
                " | ".join(cells.values()),
            )
    total = sum(c for _, c in rows)
    if str(total) != match(12, r"(?<== )\d+(?=\.)"):
        raise ValueError("Check roadmap column alignment")
    add(
        "maps",
        [11, 12],
        "roadmaps roadmap count resources links كام عدد مصدر مصادر خريطة مسار خرائط المسارات",
        f"There are {len(rows)} roadmaps with {total} free resources.",
        f"فيه {len(rows)} مسارات تعلّم فيها {total} مصدر مجاني.",
        match(11, r"roadmaps page lists .*?total\."),
    )
    names = "، ".join(k for k, _ in rows)
    add(
        "map-list",
        [11, 12],
        "list names available roadmaps ايه المتاحه اسماء",
        "The roadmaps are " + names.replace("،", ",") + ".",
        "المسارات هي " + names + ".",
        names,
    )


def scan():
    image = doc.extract_image(doc[14].get_images()[0][0])["image"]
    raw = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "ara+eng", "--psm", "6"],
        input=image,
        capture_output=True,
        check=True,
    ).stdout.decode()
    text = re.sub(r"(?<=\w)- (?=[a-z])", "", flatten(raw))
    first = re.search(r"KRAG.*?Presented by Eng\. ([A-Za-z ]+),", text)
    name = first[1]
    add(
        "krag",
        15,
        "KRAG paper club first presenter مين قدم اول ورقة بحثية",
        f"{name} presented KRAG, about an agent that builds data pipelines from natural language.",
        f"قدّم م. عمر عبد الحميد ({name}) ورقة KRAG عن بناء خطوط معالجة البيانات من وصف باللغة الطبيعية.",
        first[0],
        date="2026-10-26",
    )
    second = re.search(r"Attention.*?Presented by Eng\. Ahmed Abdelaa.", text)[
        0
    ].replace("Abdelaa|", "Abdelaal")
    add(
        "attention",
        15,
        "attention is all you need paper club second transformer مين قدم تاني",
        "Ahmed Abdelaal presented part 1 of Attention Is All You Need.",
        "قدّم م. أحمد عبدالعال الجزء الأول من Attention Is All You Need.",
        second,
        date="2026-11-28",
    )
    add(
        "paper-lead",
        15,
        "paper club lead owner مسؤول نادي الابحاث",
        "The Paper Club lead is not stated.",
        "اسم مسؤول نادي الأوراق البحثية غير معلن.",
        re.search("Who leads.*?stated", text)[0],
    )


doc = fitz.open(PDF)
if len(doc) != 19:
    raise ValueError("Expected the workshop's 19-page export")
pages = {
    i: flatten(p.get_text(clip=fitz.Rect(35, 40, 562, 790)))
    for i, p in enumerate(doc, 1)
}
# Save a comparison for the mixed-language FAQ and split table.
comparison = {}
for n in (11, 12, 16):
    layout = subprocess.check_output(
        ["pdftotext", "-layout", "-f", str(n), "-l", str(n), str(PDF), "-"]
    ).decode()
    comparison[n] = {"pymupdf": pages[n][:650], "poppler": layout.strip()[:800]}
Path("data/extraction.json").write_text(
    json.dumps(comparison, ensure_ascii=False, indent=2)
)
roadmaps()
scan()
fact(
    "about",
    2,
    r"MLOps MENA Community is a free .*?Africa\.",
    "overview what is mlops mena community about ايه مجتمع يعني تعريف",
    "{}",
    "مجتمع مجاني لتعلّم MLOps والذكاء الاصطناعي للمهندسين في الشرق الأوسط وشمال أفريقيا.",
)
fact(
    "year",
    2,
    "Founding year: TODO",
    "founded founding year established when سنة تاريخ اتأسس تأسيس امتى",
    "The founding year is not published.",
    "سنة تأسيس المجتمع غير منشورة.",
)
fact(
    "partners",
    2,
    r"Zomra \(educational platform\).*?program\)",
    "partners شركاء شراكات",
    "The listed partners are {}.",
    "الشركاء هم Zomra وDevisionX وDataCamp.",
)
fact(
    "channels",
    2,
    r"WhatsApp \(community.*?articles",
    "join channels social انضم قنوات تواصل",
    "Community channels include WhatsApp, Telegram, Discord, LinkedIn and YouTube (@MLOpsMENACommunity).",
    "تقدر تتابع المجتمع على واتساب وتليجرام وديسكورد ولينكدإن ويوتيوب (@MLOpsMENACommunity).",
)
fact(
    "members",
    2,
    r"WhatsApp 4K\+.*?1.2k\+",
    "members engineers size discord whatsapp students عدد اعضاء مهندسين واتساب ديسكورد",
    "The snapshot lists 4,000+ on WhatsApp, 900+ on Discord and 1,200+ course students.",
    "حسب بيانات الملف فيه 4,000+ على واتساب و900+ على ديسكورد و1,200+ طالب في الكورسات.",
)
fact(
    "linkedin",
    3,
    r"7,388",
    "linkedin followers لينكدان لينكدإن متابع",
    "LinkedIn had {} followers on 9 December 2026.",
    "يوم 9 ديسمبر 2026 كان عدد متابعي لينكدإن {}.",
    date="2026-12-09",
)
fact(
    "countries",
    4,
    r"Countries represented:.*?published\..*?published\.",
    "countries total events دول فعاليات",
    "{}",
    "عدد الدول وإجمالي عدد الفعاليات غير منشورين.",
)
fact(
    "founder",
    5,
    r"Aya Nasser Salama",
    "founder founded مؤسس مؤسسة اسس",
    "{} is the founder and leads AI Learning & Mentorship.",
    "مؤسّسة المجتمع هي آية ناصر سلامة، وبتقود التعليم والإرشاد في الذكاء الاصطناعي.",
)
for key, role, arabic, person in [
    (
        "platform",
        "platform and social media",
        "المنصة والسوشيال ميديا",
        "Mahmoud Abu Al-Nour",
    ),
    ("growth", "community growth and partnerships", "النمو والشراكات", "Radwa Khattab"),
    ("research", "AI research", "البحث العلمي", "Khadija Ahaidous"),
    ("mentoring", "sessions and mentorship", "الجلسات والإرشاد", "Mariam Qotob"),
    ("instructors", "AI instructors", "المدربين", "Mohamed Samy Mansour"),
    ("content", "AI content", "المحتوى", "Zakaria Ahmed"),
]:
    fact(
        key,
        5,
        person,
        role + " lead قائد مسؤول " + arabic,
        "{} leads " + role + ".",
        "المسؤول عن " + arabic + " هو {}.",
    )
fact(
    "directors",
    5,
    "Basem Abusaif.*?Hossam Mohsen",
    "team directors management مين فريق مديرين ادارة",
    "The directors listed are Basem Abusaif, Omar Salah and Hossam Mohsen.",
    "المديرون هم باسم أبو سيف وعمر صلاح وحسام محسن.",
)
fact(
    "academy",
    8,
    r"The Academy is.*?Egypt\.",
    "academy location where platform اكاديمية مقر فين",
    "The Academy is the community’s course platform, based in Cairo, Egypt.",
    "الأكاديمية هي منصة كورسات المجتمع ومقرها القاهرة في مصر.",
)
fact(
    "recordings",
    8,
    r"Live sessions run.*?paid courses\.",
    "live platform recordings where google meet تسجيلات فين بلاقي",
    "{}",
    "البث على Google Meet أو YouTube Live. التسجيلات المجانية على يوتيوب والمدفوعة في مجلد Google Drive خاص.",
)
fact(
    "pay",
    8,
    r"InstaPay.*?business days",
    "payment verification how long pay دفع المراجعة بياخد وقت تأكيد فودافون",
    "After acceptance, pay via InstaPay or Vodafone Cash and upload proof. Verification usually takes 1–2 business days.",
    "بعد القبول ادفع بإنستاباي أو فودافون كاش وارفع إثبات الدفع. المراجعة عادةً بتاخد يوم إلى يومين عمل.",
)
fact(
    "certificate",
    8,
    r"Certificates are PDF.*?English only\.",
    "certificate language verify verification شهادة لغة تحقق",
    "Certificates are English PDFs. Verify at academy.mlopsmena.com/en/verify-certificate.",
    "الشهادة PDF بالإنجليزية. رابط التحقق academy.mlopsmena.com/en/verify-certificate.",
)
fact(
    "practitioner",
    9,
    r"The MLOps Practitioner Course Junior.*?enrolled",
    "practitioner cost fee lessons enrolled free كورس مجاني كام درس طالب سعر",
    "MLOps Practitioner is free and self-paced, with 12 video lessons and 54 enrolled in the snapshot.",
    "كورس MLOps Practitioner مجاني، فيه 12 درس فيديو بتدرسهم براحتك، وعدد المسجلين وقتها 54.",
)
fact(
    "teacher",
    9,
    r"Instructor: Aya Nasser Salama",
    "practitioner instructor teaches مين بيدرس بيشرح محاضر",
    "Aya Nasser Salama teaches MLOps Practitioner.",
    "آية ناصر سلامة بتدرّس كورس MLOps Practitioner.",
)
fact(
    "paid",
    9,
    r"Forward Deployed Engineer.*?5000 EGP",
    "FDE forward deployed engineer llmops program cost fee tuition duration weeks سعر بكام كام جنيه مدة اسابيع",
    "FDE and Running LLM Systems in Production each cost EGP 5,000 for 6 weeks at 5 hours per week in the December 2026 catalog.",
    "حسب كتالوج ديسمبر 2026، سعر كل من FDE وRunning LLM Systems in Production هو 5,000 جنيه لمدة 6 أسابيع، 5 ساعات أسبوعيًا.",
)
fact(
    "starts",
    9,
    r"Start dates and instructors: not published",
    "FDE LLMOps start date instructor امتى بداية محاضر ميعاد",
    "Start dates and instructors for FDE and the LLMOps program are unpublished.",
    "مواعيد البداية وأسماء مدرّسي برنامجي FDE وLLMOps غير منشورة.",
)
fact(
    "fde",
    9,
    r"Demo → production.*?certificate",
    "fde curriculum covers topics محتوى بيتعلم",
    "FDE covers customer discovery, solution design, AI integration, deployment, handover and stakeholder communication.",
    "برنامج FDE بيغطي فهم احتياجات العميل وتصميم الحل ودمج الذكاء الاصطناعي والنشر والتسليم والتواصل.",
)
fact(
    "llm",
    10,
    r"Hosted vs self-hosted.*?cost\.",
    "llmops covers curriculum محتوى بيتعلم",
    "LLMOps covers hosted and self-hosted models, evaluation sets, tracing, monitoring, alerts and cost.",
    "البرنامج بيغطي استضافة النماذج والتقييم والتتبّع والمراقبة والتنبيهات والتكلفة.",
)
fact(
    "paths",
    10,
    "MLOps Engineer path.*?steps\\.",
    "learning paths steps مسارات خطوات",
    "MLOps Engineer has 12 steps. Kubernetes for ML and Production Python for MLOps each have 4.",
    "مسار MLOps Engineer فيه 12 خطوة. كل من Kubernetes for ML وProduction Python for MLOps فيه 4 خطوات.",
)
fact(
    "tools",
    12,
    r"guides for 89 tools",
    "guides tools ادلة أدوات دليل",
    "The community offers guides for 89 tools.",
    "المجتمع بيقدم أدلة لـ89 أداة.",
)
fact(
    "live",
    13,
    r"no live session scheduled right now",
    "next live sessions upcoming upcoming schedule الجلسة الجاية سيشن لايف القادمة",
    "At the December 2026 snapshot, no live session was scheduled. The August list was archived.",
    "وقت تجميع الملف في ديسمبر 2026 مفيش جلسة مباشرة مجدولة. جدول أغسطس مؤرشف.",
)
for key, title, date, minutes, speakers in [
    (
        "docker",
        "Docker Deep Dive",
        "2026-08-22",
        185,
        "Mahmoud Sharif & Aya Nasser Salama",
    ),
    ("api", "Hands-on FastAPI", "2026-09-12", 230, "Mohamed Samy & Aya Nasser Salama"),
    ("redis", "Redis for Semantic Caching", "2026-09-20", 35, "Omar Khalil"),
    (
        "ci",
        "Hands-on CI/CD",
        "2026-08-29",
        185,
        "Abdallah Elmalawany & Aya Nasser Salama",
    ),
]:
    evidence = pages[13].split("Current:")[1].split(title)[1].split("Salama")[0][:90]
    add(
        key,
        13,
        title + " recording speakers duration تسجيل مدة مين",
        f"{title} was recorded on {date} with {speakers} ({minutes} minutes).",
        f"تسجيل {title} بتاريخ {date} مع {speakers}، مدته {minutes} دقيقة.",
        title + evidence,
        status="recording",
        date=date,
    )
fact(
    "youtube",
    14,
    r"Subscribers:.*?checked 9 Dec 2026",
    "youtube subscribers videos channel snapshot count كام يوتيوب مشترك مشتركين فيديو القناة",
    "On 9 December 2026, @MLOpsMENACommunity had about 3,520 subscribers and 108 videos.",
    "يوم 9 ديسمبر 2026 كانت القناة فيها حوالي 3,520 مشترك و108 فيديوهات.",
    date="2026-12-09",
)
fact(
    "old",
    14,
    r"homepage block.*?1K",
    "old homepage historical قديم القديمة",
    "The old homepage snapshot listed 1,000 subscribers. It was superseded.",
    "الصفحة الرئيسية القديمة ذكرت 1,000 مشترك. الرقم ده قديم.",
    status="historical",
)
fact(
    "book",
    15,
    r"reads .*?Ahmed Abdelaal\.",
    "book club book reading title author presenter مين كتاب بيقرأ ايه مؤلف نادي الكتاب",
    "The Book Club reads Designing Machine Learning Systems by Chip Huyen, presented by Ahmed Abdelaal.",
    "نادي الكتاب بيناقش Designing Machine Learning Systems للكاتبة Chip Huyen، وبيقدّمه م. أحمد عبدالعال.",
)
fact(
    "weekly",
    15,
    r"Fixed weekly day / time: not announced publicly",
    "book club weekly schedule meeting when time يوم معاد معاده ميعاد ميعاده موعد كل اسبوع امتى أسبوعي",
    "The Book Club has no publicly announced fixed weekly slot.",
    "المعاد الأسبوعي الثابت لنادي الكتاب غير معلن.",
)
# Key scrambled FAQ answers by meaning, independently of their printed order.
for key, question, answer, tags, en, ar in [
    (
        "free",
        "Is MLOps MENA free",
        r"Yes\. Sessions.*?free side\.",
        "community free مجاني بفلوس",
        "Sessions, roadmaps, articles, guides and community support are free. Paid business services fund them.",
        "الجلسات والمسارات والمقالات والأدلة ودعم المجتمع مجانية، وبتموّلها خدمات الشركات المدفوعة.",
    ),
    (
        "background",
        "Do I need an ML background",
        r"Not for the community.*?before\.",
        "background prerequisites python practitioner خبرة متطلبات محتاج",
        "Community membership and roadmaps need no ML background. Practitioner expects basic Python and one trained model.",
        "الانضمام والمسارات مش محتاجين خلفية في ML. كورس Practitioner محتاج أساسيات Python وتكون درّبت موديل قبل كده.",
    ),
    (
        "start",
        "Which roadmap should I start with",
        r"New to the field.*?roadmap\.",
        "beginner start roadmap new ابدأ انهي مبتدئ جديد",
        "Start with Basic MLOps Engineer as a beginner, DevOps to MLOps Transition for DevOps or SRE, or Seniors if already working in MLOps.",
        "لو مبتدئ ابدأ بـBasic MLOps Engineer، ولو شغال DevOps أو SRE اختار DevOps to MLOps Transition، ولو شغال في MLOps اختار Seniors.",
    ),
    (
        "researchers",
        "Can researchers get help",
        r"Yes, with reproducibility.*?channels\.",
        "researchers help باحثين مساعدة",
        "{}",
        "المجتمع بيساعد الباحثين في قابلية تكرار النتائج والأدوات والهندسة. اعرض مشكلتك على قنوات المجتمع.",
    ),
    (
        "attendance",
        "How long does the attendance form",
        r"Until the course fully ends\.",
        "attendance form open استمارة الحضور فورم",
        "The attendance form stays open until the course ends.",
        "فورم الحضور بيفضل مفتوح لحد نهاية الكورس.",
    ),
    (
        "quiz",
        "How do I get a certificate",
        r"Watch all required videos.*?quiz\.",
        "practitioner certificate score quiz pass اجيب شهادة كويز نسبة",
        "{}",
        "أكمل كل الفيديوهات المطلوبة أو علّم عليها كمكتملة، وجيب 80% على الأقل في كل كويز.",
    ),
]:
    match(16, re.escape(question))
    fact(key, 16, answer, question + " " + tags, en, ar)
fact(
    "refund",
    17,
    r"Paid courses.*?No fees deducted\.",
    "refund courses policy استرجاع فلوس استرداد الغاء",
    "{}",
    "الاسترداد كامل قبل البداية، أو خلال 7 أيام من أول جلسة أو من التسجيل للدراسة الذاتية بشرط عدم صدور الشهادة. بعد كده مفيش استرداد.",
)
fact(
    "consult",
    17,
    r"Consultations: cancel.*?not refunded\.",
    "consultation cancel refund استشارة الغاء",
    "{}",
    "للاسترداد الكامل الغِ الاستشارة قبلها بـ24 ساعة على الأقل، أو غيّر الموعد مرة مع نفس الخبير.",
)
fact(
    "business",
    18,
    r"Prices: none published.*?call\.",
    "company services pricing شركات أسعار",
    "Company service prices are unpublished. The team provides a proposal after an initial call.",
    "أسعار خدمات الشركات غير معلنة. الفريق بيقدم عرض بعد مكالمة أولية.",
)
fact(
    "contact",
    18,
    r"hello@mlopsmena.com.*?contact\.",
    "contact email support booking تواصل ايميل حجز",
    "Email hello@mlopsmena.com for community questions. For academy support use academy.mlopsmena.com/en/contact.",
    "للتواصل العام hello@mlopsmena.com، وللأكاديمية academy.mlopsmena.com/en/contact.",
    section="15. Contact",
)
fact(
    "event",
    18,
    r"GDG Assiut offline.*?Assiut\.",
    "GDG assiut workshop where when ورشة اسيوط جامعة",
    "The GDG Assiut workshop took place at Badr University in Assiut on 10 December 2026.",
    "ورشة GDG أسيوط كانت في جامعة بدر بأسيوط يوم 10 ديسمبر 2026.",
    section="14. Upcoming",
    date="2026-12-10",
)
with open("data/clean.jsonl", "w") as out:
    for record in records.values():
        out.write(json.dumps(record, ensure_ascii=False) + "\n")
print(len(records), "unique bilingual records")
