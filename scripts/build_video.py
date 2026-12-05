
import os
import subprocess
import json
import sys

SCENES_DIR = "assets/scenes"
TEMP_DIR = "temp"
OUTPUT_DIR = "output"
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "final-video.mp4")

SCENE_COUNT = 5
DURATION = 10
WIDTH = 720
HEIGHT = 1280


def run(command):
    subprocess.run(command, check=True)


def has_audio(path):
    result = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-select_streams", "a:0",
            "-show_entries", "stream=codec_type",
            "-of", "json", path
        ],
        capture_output=True,
        text=True,
        check=True
    )
    return bool(json.loads(result.stdout).get("streams"))


def main():
    os.makedirs(TEMP_DIR, exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    normalized = []

    for number in range(1, SCENE_COUNT + 1):
        source = os.path.join(
            SCENES_DIR, f"scene{number}.mp4"
        )

        if not os.path.isfile(source):
            raise FileNotFoundError(
                f"Missing video: {source}"
            )

        target = os.path.join(
            TEMP_DIR, f"scene{number}.mp4"
        )

        video_filter = (
            f"scale={WIDTH}:{HEIGHT}:"
            "force_original_aspect_ratio=decrease,"
            f"pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2,"
            "setsar=1,fps=30,format=yuv420p"
        )

        command = [
            "ffmpeg", "-y",
            "-i", source,
            "-t", str(DURATION),
            "-vf", video_filter,
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "23",
            "-r", "30"
        ]

        if has_audio(source):
            command += [
                "-af", "aresample=44100",
                "-c:a", "aac",
                "-b:a", "128k",
                "-ar", "44100",
                "-ac", "2"
            ]
        else:
            command += [
                "-f", "lavfi",
                "-i",
                "anullsrc=channel_layout=stereo:sample_rate=44100",
                "-map", "0:v:0",
                "-map", "1:a:0",
                "-c:a", "aac",
                "-b:a", "128k",
                "-ar", "44100",
                "-ac", "2",
                "-shortest"
            ]

        command.append(target)

        print(f"Preparing scene {number}/5...")
        run(command)
        normalized.append(target)

    list_file = os.path.join(TEMP_DIR, "videos.txt")

    with open(list_file, "w", encoding="utf-8") as file:
        for video in normalized:
            file.write(
                f"file '{os.path.abspath(video)}'\n"
            )

    print("Joining five scenes...")

    run([
        "ffmpeg", "-y",
        "-f", "concat",
        "-safe", "0",
        "-i", list_file,
        "-c", "copy",
        "-movflags", "+faststart",
        OUTPUT_FILE
    ])

    print("SUCCESS:", OUTPUT_FILE)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("BUILD FAILED:", error)
        sys.exit(1)
