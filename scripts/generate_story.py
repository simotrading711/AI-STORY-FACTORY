import os
import json
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

API_KEY = os.environ.get("GEMINI_API_KEY")
if not API_KEY:
    raise SystemExit("Missing GEMINI_API_KEY. Add it in GitHub repository Actions secrets.")

MODEL = "gemini-3.5-flash-lite"
URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent?key={API_KEY}"

prompt = """
أنت كاتب ومخرج قصص قصيرة مغربية محترف.
أنشئ حزمة فيديو عمودي مدته المستهدفة 60 ثانية، باللغة الدارجة المغربية الطبيعية.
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
  {"number":1,"duration_seconds":10,"visual_prompt":"وصف بصري سينمائي مفصل بالإنجليزية لتوليد مشهد عمودي 9:16، مع وصف الشخصيات والملابس والإضاءة والكاميرا","dialogue":"الحوار بالدارجة أو فارغ"},
  {"number":2,"duration_seconds":10,"visual_prompt":"...","dialogue":"..."}
 ],
 "caption": "وصف قصير للنشر بالدارجة",
 "hashtags": ["#قصص_واقعية","#قصص_مؤثرة","#المغرب"],
 "continuity_notes": "وصف ثابت للشخصيات والملابس والأماكن"
}
يجب أن يحتوي scenes على 6 عناصر بالضبط. لا تدّع أن القصة واقعية إذا كانت خيالية.
"""

payload = {
    "contents": [{"parts": [{"text": prompt}]}],
    "generationConfig": {
        "temperature": 0.85,
        "responseMimeType": "application/json"
    }
}

req = urllib.request.Request(
    URL,
    data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST"
)

try:
    with urllib.request.urlopen(req, timeout=90) as response:
        data = json.loads(response.read().decode("utf-8"))
except urllib.error.HTTPError as e:
    detail = e.read().decode("utf-8", errors="replace")
    raise SystemExit(f"Gemini API error {e.code}: {detail}")
except Exception as e:
    raise SystemExit(f"Request failed: {e}")

try:
    raw = data["candidates"][0]["content"]["parts"][0]["text"]
    story = json.loads(raw)
except Exception:
    raise SystemExit("Gemini response was not valid JSON. Run again or adjust the prompt.")

if len(story.get("scenes", [])) != 6:
    raise SystemExit("Expected exactly 6 scenes; received a different count.")

today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
out = Path("output")
out.mkdir(exist_ok=True)

json_path = out / f"{today}-story.json"
md_path = out / f"{today}-story.md"
json_path.write_text(json.dumps(story, ensure_ascii=False, indent=2), encoding="utf-8")

lines = [
    f"# {story.get('title', 'قصة اليوم')}",
    "",
    f"**الافتتاحية:** {story.get('hook', '')}",
    "",
    "## التعليق الصوتي",
    story.get("voiceover", ""),
    "",
    "## المشاهد الستة"
]
for scene in story["scenes"]:
    lines += [
        "",
        f"### المشهد {scene.get('number')} — {scene.get('duration_seconds')} ثوانٍ",
        f"**البرومبت البصري:** {scene.get('visual_prompt', '')}",
        f"**الحوار:** {scene.get('dialogue', '')}"
    ]
lines += [
    "",
    "## النشر",
    f"**الوصف:** {story.get('caption', '')}",
    "**الهاشتاغات:** " + " ".join(story.get("hashtags", [])),
    "",
    "## ملاحظات استمرارية الشخصيات",
    story.get("continuity_notes", "")
]
md_path.write_text("\n".join(lines), encoding="utf-8")
print(f"Created {json_path} and {md_path}")
