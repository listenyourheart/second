#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
DocuGen AI: A CLI tool for generating documentaries from a topic.
"""
import argparse
import sys
import os
import json
import time
import logging
import google.generativeai as genai
from google.genai import types
import wave
from pydub import AudioSegment
import tempfile
from mutagen.mp3 import MP3
import pollinations
from moviepy.editor import ImageClip, concatenate_videoclips, AudioFileClip, CompositeVideoClip

# --- Configuration ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# --- Function Definitions ---

def generate_script(topic: str, minutes: int, lang: str) -> dict:
    """Generates a documentary script using the Gemini API."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        logging.error("GEMINI_API_KEY environment variable not set.")
        sys.exit(1)

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel('gemini-1.5-flash')

    num_segments = max(3, min(8, minutes // 2))
    prompt = (
        f"Write a {minutes}-minute documentary script on '{topic}' in {lang}. "
        f"The target audience is general. The tone should be informative and engaging. "
        f"Assume a narration speed of 150 words per minute. "
        f"Divide the script into {num_segments} segments. "
        "For each segment, provide a title, a narration of 150-300 words, and a list of 5 descriptive keywords for image generation. "
        "Ensure the narrative is factual, coherent, and engaging. Please verify facts from reliable sources. "
        "Return the output as a single JSON object with a key 'segments', which is a list of segment objects. "
        "Each segment object should have 'title', 'narration', and 'keywords' keys. "
        "Example format: {\"segments\": [{\"title\": \"...\", \"narration\": \"...\", \"keywords\": [\"...\", \"...\"]}]}"
    )

    for attempt in range(3):
        try:
            logging.info(f"Generating script for '{topic}' (Attempt {attempt + 1}/3)...")
            response = model.generate_content(prompt)
            # Clean the response text to ensure it's valid JSON
            cleaned_response_text = response.text.strip().replace('`', '').replace('json', '')
            script = json.loads(cleaned_response_text)
            logging.info("Script generated successfully.")
            return script
        except (json.JSONDecodeError, Exception) as e:
            logging.error(f"Error generating script: {e}")
            if attempt < 2:
                time.sleep(2 ** attempt)
            else:
                logging.error("Failed to generate script after 3 attempts.")
                sys.exit(1)
    return {}


def generate_tts(script: dict, temp_dir: str) -> (str, list):
    """Generates TTS audio for the script using the Gemini API and returns the full audio path and segment durations."""

    def wave_file(filename, pcm, channels=1, rate=24000, sample_width=2):
        with wave.open(filename, "wb") as wf:
            wf.setnchannels(channels)
            wf.setsampwidth(sample_width)
            wf.setframerate(rate)
            wf.writeframes(pcm)

    client = genai.Client()
    segment_durations = []
    combined_audio = AudioSegment.empty()

    for i, segment in enumerate(script['segments']):
        narration = segment['narration']
        try:
            logging.info(f"Generating audio for segment {i + 1}...")
            response = client.models.generate_content(
                model="gemini-2.5-flash-preview-tts",
                contents=narration,
                config=types.GenerateContentConfig(
                    response_modalities=["AUDIO"],
                    speech_config=types.SpeechConfig(
                        voice_config=types.VoiceConfig(
                            prebuilt_voice_config=types.PrebuiltVoiceConfig(
                                voice_name='Charon', # Using a consistent, informative voice
                            )
                        )
                    ),
                )
            )
            data = response.candidates[0].content.parts[0].inline_data.data

            # Save the WAV file to the temporary directory
            segment_audio_path = os.path.join(temp_dir, f"segment_{i}.wav")
            wave_file(segment_audio_path, data)

            # Load the WAV file with pydub, get duration, and append to combined audio
            audio_segment = AudioSegment.from_wav(segment_audio_path)
            segment_durations.append(audio_segment.duration_seconds)
            combined_audio += audio_segment

            logging.info(f"Audio for segment {i + 1} generated successfully.")

        except Exception as e:
            logging.error(f"Error generating TTS for segment {i + 1}: {e}")
            sys.exit(1)

    # Export the combined audio as an MP3 file
    full_audio_path = os.path.join(temp_dir, "full_audio.mp3")
    combined_audio.export(full_audio_path, format="mp3")
    logging.info(f"Full audio saved to {full_audio_path}")
    return full_audio_path, segment_durations


def generate_images(script: dict, temp_dir: str) -> list:
    """Generates images for the script using the Pollinations SDK."""
    image_paths = []

    # Initialize the image model once
    try:
        image_model = pollinations.image(
            model="flux",
            width=1024,
            height=576,
            nologo=True
        )
    except Exception as e:
        logging.error(f"Failed to initialize Pollinations image model: {e}")
        sys.exit(1)

    for i, segment in enumerate(script['segments']):
        keywords_str = ", ".join(segment['keywords'])
        prompt = f"Documentary-style realistic image: {keywords_str}"

        for j in range(2):  # Generate 2 images per segment
            image_path = os.path.join(temp_dir, f"segment_{i}_image_{j}.jpg")
            for attempt in range(3):
                try:
                    logging.info(f"Generating image {j + 1}/2 for segment {i + 1} (Attempt {attempt + 1}/3)...")

                    image_model.generate(
                        prompt=prompt,
                        save=True,
                        file=image_path
                    )

                    image_paths.append(image_path)
                    logging.info(f"Image {j + 1}/2 for segment {i + 1} saved to {image_path}")
                    break  # Success
                except Exception as e:
                    logging.error(f"Error generating image for segment {i + 1} on attempt {attempt + 1}: {e}")
                    if attempt < 2:
                        time.sleep(2 ** attempt)
                    else:
                        logging.error(f"Failed to generate image for segment {i + 1} after 3 attempts.")
                        sys.exit(1)
    return image_paths


def assemble_video(image_paths: list, segment_durations: list, full_audio_path: str, output_path: str):
    """Assembles the final video from images and audio."""
    clips = []

    # Each segment has 2 images. Iterate through segments.
    num_segments = len(segment_durations)
    for i in range(num_segments):
        # Calculate start and end index for images of the current segment
        start_index = i * 2

        # Ensure there are enough images for the segment
        if start_index + 1 >= len(image_paths):
            logging.warning(f"Not enough images for segment {i+1}. Skipping this segment in video assembly.")
            continue

        image_path1 = image_paths[start_index]
        image_path2 = image_paths[start_index + 1]

        duration_per_image = segment_durations[i] / 2

        # Create two clips for the segment
        clip1 = ImageClip(image_path1, duration=duration_per_image)
        clip2 = ImageClip(image_path2, duration=duration_per_image)

        transition_duration = 0.5
        if duration_per_image <= transition_duration:
            logging.warning(f"Segment {i+1} duration is too short for a crossfade transition. Concatenating images instead.")
            segment_clip = concatenate_videoclips([clip1, clip2]).set_duration(segment_durations[i])
        else:
            # Create a composite video clip for the segment with a 0.5s crossfade
            segment_clip = CompositeVideoClip([
                clip1,
                clip2.set_start(duration_per_image - transition_duration).crossfadein(transition_duration)
            ])
            # Set the duration of the composed segment clip to the total segment duration
            segment_clip = segment_clip.set_duration(segment_durations[i])

        clips.append(segment_clip)

    if not clips:
        logging.error("No video clips were created. Aborting video assembly.")
        return

    final_clip = concatenate_videoclips(clips)

    # Add the full audio to the final video
    audio = AudioFileClip(full_audio_path)
    final_clip = final_clip.set_audio(audio)

    # Set the FPS and write the final video file
    final_clip.write_videofile(output_path, fps=24, codec='libx264')
    logging.info(f"Final video saved to {output_path}")


def validate_args(args):
    """Validate the command-line arguments."""
    if len(args.topic) <= 10:
        print("Error: Topic must be more than 10 characters long.")
        sys.exit(1)
    if not 1 <= args.minutes <= 60:
        print("Error: Minutes must be between 1 and 60.")
        sys.exit(1)
    supported_langs = {"en": "en-US", "fr": "fr-FR", "es": "es-ES"}
    if args.lang not in supported_langs:
        print(f"Error: Unsupported language '{args.lang}'. Supported languages are: {', '.join(supported_langs.keys())}")
        sys.exit(1)
    args.lang_code = supported_langs[args.lang]

def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='DocuGen AI: Generate documentaries from a topic.')
    parser.add_argument('--topic', type=str, required=True, help='The topic of the documentary.')
    parser.add_argument('--minutes', type=int, required=True, help='The duration of the documentary in minutes.')
    parser.add_argument('--lang', type=str, required=True, help='The language of the documentary (e.g., "en", "fr", "es").')
    parser.add_argument('--output', type=str, default='doc.mp4', help='The output file name.')
    args = parser.parse_args()
    validate_args(args)

    script = generate_script(args.topic, args.minutes, args.lang)
    if not script or 'segments' not in script:
        logging.error("Failed to generate a valid script.")
        sys.exit(1)

    with tempfile.TemporaryDirectory() as temp_dir:
        logging.info(f"Created temporary directory: {temp_dir}")

        full_audio_path, segment_durations = generate_tts(script, temp_dir)

        logging.info("TTS generation complete.")
        logging.info(f"Full audio path: {full_audio_path}")
        logging.info(f"Segment durations: {segment_durations}")

        image_paths = generate_images(script, temp_dir)
        logging.info(f"Generated {len(image_paths)} images.")
        logging.info(f"Image paths: {image_paths}")

        assemble_video(image_paths, segment_durations, full_audio_path, args.output)

        print(f"\nDocumentary '{args.output}' generated successfully!")
        print("Disclaimer: This video is AI-generated. Please fact-check the content for accuracy.")


if __name__ == '__main__':
    main()
