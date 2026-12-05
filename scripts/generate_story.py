
import os
import json
import time
import random
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path
from email.utils import parsedate_to_datetime

API_KEY = os.environ.get("GEMINI_API_KEY")

if not API_KEY:
    raise SystemExit(
        "Missing GEMINI_API_KEY. Add it in GitHub Actions secrets."
    )

MODEL = "gemini-3.5-flash-lite"

URL = (
    f"https://generativelanguage.googleapis.com/v1beta/"
    f"models/{MODEL}:generateContent?key={API_KEY}"
)

MAX_ATTEMPTS = 6

prompt = """
أنت كاتب ومخرج قصص قصيرة مغربية محترف.

أنشئ حزمة فيديو عمودي مدته 60 ثانية باللغة الدارجة المغربية الطبيعية.

الموضوع: قصة إنسانية حزينة ومؤثرة، أصلية، بلا عنف صادم أو استغلال للمآسي.

اجعل الشخصيات والأماكن مغربية، والحوار قصيراً وطبيعياً.

قسّم الفيديو إلى 6 مشاهد متتابعة، كل مشهد حوالي 10 ثوانٍ.

حافظ على ثبات شكل الشخصيات وملابسها ومكان الأحداث بين المشاهد.

أخرج JSON صالحاً فقط، بلا Markdown، بهذا الشكل:

{
 "title": "عنوان قصير",
 "hook": "جملة افتتاحية تشد الانتباه",
 "voiceover": "نص التعليق الصوتي كاملاً بالدارجة، مناسب لحوالي 60 ثانية",
 "scenes": [
  {
   "number": 1,
   "duration_seconds": 10,
   "visual_prompt": "وصف بصري سينمائي مفصل بالإنجليزية لتوليد مشهد عمودي 9:16، مع وصف الشخصيات والملابس والإضاءة والكاميرا",
   "dialogue": "الحوار بالدارجة أو فارغ"
  },
  {
   "number": 2,
   "duration_seconds": 10,
   "visual_prompt": "وصف المشهد الثاني",
   "dialogue": "الحوار"
  }
 ],
 "caption": "وصف قصير للنشر بالدارجة",
 "hashtags": [
  "#قصص_واقعية",
  "#قصص_مؤثرة",
  "#المغرب"
 ],
 "continuity_notes": "وصف ثابت للشخصيات والملابس والأماكن"
}

يجب أن يحتوي scenes على 6 عناصر بالضبط.
لا تدّع أن القصة واقعية إذا كانت خيالية.
"""

payload = {
    "contents": [
        {
            "parts": [
                {"text": prompt}
            ]
        }
    ],
    "generationConfig": {
        "temperature": 0.85,
        "responseMimeType": "application/json"
    }
}


def get_retry_delay(error, attempt):
    delay = min(10 * (2 ** (attempt - 1)), 90)

    retry_after = error.headers.get("Retry-After")

    if retry_after:
        try:
            return min(max(float(retry_after), 1), 120)
        except ValueError:
            try:
                retry_date = parsedate_to_datetime(retry_after)
                seconds = (
                    retry_date - datetime.now(timezone.utc)
                ).total_seconds()

                return min(max(seconds, 1), 120)
            except Exception:
                pass

    return delay + random.uniform(0, 3)


def generate_story():
    for attempt in range(1, MAX_ATTEMPTS + 1):

        print(
            f"Gemini request: attempt {attempt}/{MAX_ATTEMPTS}"
        )

        req = urllib.request.Request(
            URL,
            data=json.dumps(
                payload,
                ensure_ascii=False
            ).encode("utf-8"),
            headers={
                "Content-Type": "application/json"
            },
            method="POST"
        )

        try:
            with urllib.request.urlopen(
                req,
                timeout=120
            ) as response:

                data = json.loads(
                    response.read().decode("utf-8")
                )

                return data

        except urllib.error.HTTPError as error:

            detail = error.read().decode(
                "utf-8",
                errors="replace"
            )

            retryable = error.code in (
                429, 500, 502, 503, 504
            )

            if retryable and attempt < MAX_ATTEMPTS:

                delay = get_retry_delay(
                    error,
                    attempt
                )

                print(
                    f"Gemini error {error.code}. "
                    f"Retrying in {delay:.1f} seconds."
                )

                time.sleep(delay)
                continue

            raise SystemExit(
                f"Gemini API error {error.code}: {detail}"
            )

        except (
            urllib.error.URLError,
            TimeoutError,
            ConnectionError
        ) as error:

            if attempt < MAX_ATTEMPTS:

                delay = min(
                    10 * (2 ** (attempt - 1)),
                    90
                )

                print(
                    f"Connection problem: {error}. "
                    f"Retrying in {delay} seconds."
                )

                time.sleep(delay)
                continue

            raise SystemExit(
                f"Request failed after {MAX_ATTEMPTS} attempts: {error}"
            )

        except Exception as error:

            raise SystemExit(
                f"Unexpected error: {error}"
            )

    raise SystemExit("Gemini could not generate the story.")


data = generate_story()

try:
    candidates = data.get("candidates", [])

    if not candidates:
        raise ValueError("No candidates returned by Gemini.")

    parts = candidates[0]["content"]["parts"]

    raw = next(
        part["text"]
        for part in parts
        if "text" in part
    )

    story = json.loads(raw)

except Exception as error:
    raise SystemExit(
        f"Gemini response was not valid JSON: {error}"
    )

scenes = story.get("scenes", [])

if len(scenes) != 6:
    raise SystemExit(
        f"Expected 6 scenes; received {len(scenes)}."
    )

required_fields = [
    "title",
    "hook",
    "voiceover",
    "caption",
    "hashtags",
    "continuity_notes"
]

for field in required_fields:
    if field not in story:
        raise SystemExit(
            f"Missing required field: {field}"
        )

for index, scene in enumerate(scenes, start=1):
    for field in (
        "number",
        "duration_seconds",
        "visual_prompt",
        "dialogue"
    ):
        if field not in scene:
            raise SystemExit(
                f"Scene {index} is missing {field}."
            )

today = datetime.now(timezone.utc).strftime(
    "%Y-%m-%d"
)

out = Path("output")
out.mkdir(exist_ok=True)

json_path = out / f"{today}-story.json"
md_path = out / f"{today}-story.md"

json_path.write_text(
    json.dumps(
        story,
        ensure_ascii=False,
        indent=2
    ),
    encoding="utf-8"
)

lines = [
    f"# {story['title']}",
    "",
    f"**الافتتاحية:** {story['hook']}",
    "",
    "## التعليق الصوتي",
    story["voiceover"],
    "",
    "## المشاهد الستة"
]

for scene in scenes:
    lines.extend([
        "",
        f"### المشهد {scene['number']} — "
        f"{scene['duration_seconds']} ثوانٍ",
        "",
        f"**البرومبت البصري:** {scene['visual_prompt']}",
        "",
        f"**الحوار:** {scene['dialogue']}"
    ])

lines.extend([
    "",
    "## النشر",
    "",
    f"**الوصف:** {story['caption']}",
    "",
    "**الهاشتاغات:** "
    + " ".join(story["hashtags"]),
    "",
    "## ملاحظات استمرارية الشخصيات",
    "",
    story["continuity_notes"]
])

md_path.write_text(
    "\n".join(lines),
    encoding="utf-8"
)

print("=" * 45)
print("SUCCESS: Story generated successfully!")
print(f"JSON: {json_path}")
print(f"Markdown: {md_path}")
print("=" * 45)
