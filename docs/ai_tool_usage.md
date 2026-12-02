# AI Tools & Libraries Used During Development

## Application Runtime AI & ML Components
- **Ultralytics YOLO (`yolov8n.pt`)**: Optional CPU-compatible object detection for uploaded surveillance videos.
- **OpenCV (`opencv-python`)**: Video decoding, configurable frame extraction, bounding-box rendering, and HSV crop color analysis.
- **Hugging Face Transformers (`Salesforce/blip-image-captioning-base`)**: Optional CPU-compatible image captioning for natural-language frame descriptions.
- **LangChain (`langchain`, `langchain-core`)**: Retrieval orchestration (`RunnableLambda`, `ChatPromptTemplate`) grounding assistant responses in SQLite evidence, with optional OpenAI/Gemini chat model support and deterministic fallback.

## Engineering Assistance
- **AI Coding Assistant (Antigravity / Gemini)**: Used for architecture design, modular Python implementation, Streamlit CSS/UI engineering, automated `pytest` test authoring, scalability benchmark execution, and technical documentation drafting. All generated code, tests, and benchmarks were executed and verified directly in the local environment.
