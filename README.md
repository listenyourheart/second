# DocuGen AI

DocuGen AI is a powerful command-line tool that leverages a suite of AI technologies to automatically generate short, engaging documentaries on any given topic. Simply provide a topic, duration, and language, and DocuGen AI will handle the rest—from scriptwriting to video assembly.

## Features

-   **AI-Powered Script Generation:** Uses Google's Gemini 1.5 Flash to create a well-structured and informative documentary script.
-   **Automated Narration:** Employs Google Cloud Text-to-Speech to generate high-quality, natural-sounding narration for the script.
-   **Stunning Visuals:** Generates relevant, documentary-style images using the Pollinations AI SDK.
-   **Automatic Video Assembly:** Seamlessly combines the narration and images into a final MP4 video file using `moviepy`.
-   **Multi-language Support:** Supports documentary generation in English (`en`), French (`fr`), and Spanish (`es`).

## How it Works

The process is fully automated:

1.  **Script Generation:** Based on your topic, DocuGen AI prompts Gemini to create a JSON-structured script, complete with segments, narration, and keywords for visuals.
2.  **Text-to-Speech:** Each narration segment is converted into an MP3 audio file. These are then concatenated into a single audio track.
3.  **Image Generation:** For each segment, the tool uses the generated keywords to create two relevant, high-resolution images.
4.  **Video Assembly:** The generated images are timed to the narration segments and compiled into a video, with the audio track overlaid. The final output is a 24 FPS MP4 video.

## Installation

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/your-username/docugen-ai.git
    cd docugen-ai
    ```

2.  **Install the required packages:**
    ```bash
    pip install -r requirements.txt
    ```

## Setup

Before running the application, you need to configure a few environment variables for the AI services.

1.  **Gemini API Key:**
    -   Go to the [Google Cloud Console](https://console.cloud.google.com/).
    -   Enable the "Vertex AI API" for your project.
    -   Create an API key under "APIs & Services" -> "Credentials".
    -   Set the `GEMINI_API_KEY` environment variable:
        ```bash
        export GEMINI_API_KEY="your-gemini-api-key"
        ```

2.  **Google Cloud Authentication (for Text-to-Speech):**
    -   In the Google Cloud Console, create a service account with the "Cloud Text-to-Speech API User" role.
    -   Download the JSON key file for this service account.
    -   Set the `GOOGLE_APPLICATION_CREDENTIALS` environment variable to the path of your JSON key file:
        ```bash
        export GOOGLE_APPLICATION_CREDENTIALS="/path/to/your/key.json"
        ```

3.  **Pollinations AI (for Image Generation):**
    -   *(Note: The `pollinations` library usage is based on the provided prompt. You may need to consult its official documentation for specific setup or authentication requirements.)*

## Usage

Run the script from your terminal with the following arguments:

```bash
python docugen.py --topic "The History of Artificial Intelligence" --minutes 5 --lang "en" --output "ai_documentary.mp4"
```

### Arguments

-   `--topic`: (Required) The topic of the documentary. Must be more than 10 characters long.
-   `--minutes`: (Required) The desired duration of the documentary in minutes (between 1 and 60).
-   `--lang`: (Required) The language of the documentary. Supported languages: `"en"`, `"fr"`, `"es"`.
-   `--output`: (Optional) The name of the output video file. Defaults to `"doc.mp4"`.

## Disclaimer

This tool is a proof-of-concept and uses AI to generate all content, including text, audio, and images. The generated information may contain inaccuracies. **Always fact-check the content** of the documentaries before sharing or using them for educational purposes.
