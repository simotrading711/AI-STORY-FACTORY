
import os
import json
import time
import random
import urllib.request
import urllib.error
from datetime import datetime

# ==========================================
# AI STORY FACTORY - 5 SCENES VERSION
# ==========================================

API_KEY = os.getenv("GEMINI_API_KEY")
MODEL = "gemini-3.5-flash-lite"

OUTPUT_DIR = "output"
TOTAL_SCENES = 5
SCENE_DURATION = 10
TOTAL_DURATION = TOTAL_SCENES * SCENE_DURATION

os.makedirs(OUTPUT_DIR, exist_ok=True)


def generate_prompt():
    return f"""
You are a professional cinematic storyteller and AI video prompt engineer.

Create one emotional, realistic Moroccan short film.

LANGUAGE:
- Story and dialogue must be in Moroccan Darija.
- Video generation prompts must be written in English.
- Dialogue must sound natural and emotional.

VIDEO SETTINGS:
- Total duration: {TOTAL_DURATION} seconds.
- Exactly {TOTAL_SCENES} scenes.
- Each scene must last exactly {SCENE_DURATION} seconds.
- Vertical video, 9:16.
- Resolution target: 720p.
- Cinematic realistic visual style.

STORY REQUIREMENTS:
- Create an original emotional story.
- Strong opening hook in the first scene.
- Clear events and emotional progression.
- Powerful ending with a memorable message.
- Use Moroccan characters and authentic Moroccan locations.
- Keep the same characters, faces, hairstyles and clothes
  consistent throughout all five scenes.

IMPORTANT:
Each scene must contain:
1. scene_number
2. duration_seconds
3. scene_description in Moroccan Darija
4. visual_prompt in detailed English for Google Flow
5. camera_movement in English
6. dialogue in Moroccan Darija
7. sound_effects in English

The five scenes must connect naturally as one film.

Return ONLY valid JSON using this structure:

{{
  "title": "عنوان القصة بالدارجة",
  "description": "وصف مختصر للقصة بالدارجة",
  "duration_seconds": 50,
  "aspect_ratio": "9:16",
  "resolution": "720p",
  "characters": [
    {{
      "name": "اسم الشخصية",
      "appearance": "Detailed appearance in English",
      "clothing": "Exact clothing description in English"
    }}
  ],
  "scenes": [
    {{
      "scene_number": 1,
      "duration_seconds": 10,
      "scene_description": "وصف المشهد بالدارجة",
      "visual_prompt": "Detailed cinematic English prompt",
      "camera_movement": "Camera movement in English",
      "dialogue": "الحوار بالدارجة",
      "sound_effects": "Sound effects in English"
    }}
  ]
}}

Return exactly five scenes, numbered 1 to 5.
Do not add Markdown or explanations outside JSON.
"""


def call_gemini():
    if not API_KEY:
        raise RuntimeError(
            "GEMINI_API_KEY is missing from environment variables."
        )

    url = (
        "https://generativelanguage.googleapis.com/"
        f"v1beta/models/{MODEL}:generateContent"
        f"?key={API_KEY}"
    )

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": generate_prompt()}
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0.9,
            "responseMimeType": "application/json"
        }
    }

    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    for attempt in range(6):
        try:
            with urllib.request.urlopen(
                request, timeout=120
            ) as response:
                result = json.loads(
                    response.read().decode("utf-8")
                )

            return result["candidates"][0]["content"]["parts"][0]["text"]

        except urllib.error.HTTPError as error:
            error_body = error.read().decode(
                "utf-8", errors="replace"
            )

            retry_codes = [429, 500, 502, 503, 504]

            if error.code not in retry_codes or attempt == 5:
                raise RuntimeError(
                    f"Gemini API error {error.code}: {error_body}"
                )

            retry_after = error.headers.get("Retry-After")
            try:
                wait_seconds = float(retry_after)
            except (TypeError, ValueError):
                wait_seconds = min(60, 5 * (2 ** attempt))

            wait_seconds += random.uniform(0, 2)

            print(
                f"Gemini busy (HTTP {error.code}). "
                f"Retrying in {wait_seconds:.1f} seconds..."
            )
            time.sleep(wait_seconds)

        except (urllib.error.URLError, TimeoutError) as error:
            if attempt == 5:
                raise RuntimeError(
                    f"Connection failed: {error}"
                )

            wait_seconds = min(60, 5 * (2 ** attempt))
            print(
                f"Connection issue. Retrying in "
                f"{wait_seconds} seconds..."
            )
            time.sleep(wait_seconds)


def clean_json(text):
    text = text.strip()

    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    return json.loads(text)


def validate_story(story):
    scenes = story.get("scenes")

    if not isinstance(scenes, list):
        raise ValueError("The scenes field must be a list.")

    if len(scenes) != TOTAL_SCENES:
        raise ValueError(
            f"Expected exactly {TOTAL_SCENES} scenes, "
            f"received {len(scenes)}."
        )

    for index, scene in enumerate(scenes, start=1):
        if scene.get("scene_number") != index:
            raise ValueError(
                f"Scene {index} has an incorrect scene number."
            )

        if scene.get("duration_seconds") != SCENE_DURATION:
            raise ValueError(
                f"Scene {index} must be 10 seconds."
            )

        required_fields = [
            "scene_description",
            "visual_prompt",
            "camera_movement",
            "dialogue",
            "sound_effects"
        ]

        for field in required_fields:
            if not scene.get(field):
                raise ValueError(
                    f"Scene {index} is missing: {field}"
                )

    story["duration_seconds"] = TOTAL_DURATION
    story["aspect_ratio"] = "9:16"
    story["resolution"] = "720p"


def save_story(story):
    date_name = datetime.now().strftime("%Y-%m-%d")

    json_path = os.path.join(
        OUTPUT_DIR, f"{date_name}-story.json"
    )

    md_path = os.path.join(
        OUTPUT_DIR, f"{date_name}-story.md"
    )

    with open(json_path, "w", encoding="utf-8") as file:
        json.dump(
            story,
            file,
            ensure_ascii=False,
            indent=2
        )

    with open(md_path, "w", encoding="utf-8") as file:
        file.write(f"# {story.get('title', 'قصة جديدة')}\n\n")
        file.write(f"{story.get('description', '')}\n\n")
        file.write("## الشخصيات\n\n")

        for character in story.get("characters", []):
            file.write(f"### {character.get('name', '')}\n")
            file.write(
                f"- Appearance: {character.get('appearance', '')}\n"
            )
            file.write(
                f"- Clothing: {character.get('clothing', '')}\n\n"
            )

        file.write("## المشاهد الخمسة\n\n")

        for scene in story["scenes"]:
            file.write(
                f"### المشهد {scene['scene_number']} "
                f"({scene['duration_seconds']} ثواني)\n\n"
            )
            file.write(
                f"**وصف المشهد:** "
                f"{scene['scene_description']}\n\n"
            )
            file.write(
                f"**Google Flow Prompt:**\n"
                f"{scene['visual_prompt']}\n\n"
            )
            file.write(
                f"**Camera:** {scene['camera_movement']}\n\n"
            )
            file.write(
                f"**الحوار:** {scene['dialogue']}\n\n"
            )
            file.write(
                f"**Sound:** {scene['sound_effects']}\n\n"
            )
            file.write("---\n\n")

    print(f"Story saved: {json_path}")
    print(f"Markdown saved: {md_path}")


def main():
    print("AI STORY FACTORY starting...")
    print("Generating one 50-second story...")
    print("Exactly 5 scenes x 10 seconds.")

    response_text = call_gemini()
    story = clean_json(response_text)

    validate_story(story)
    save_story(story)

    print("SUCCESS: 5 scenes generated successfully.")


if __name__ == "__main__":
    main()
