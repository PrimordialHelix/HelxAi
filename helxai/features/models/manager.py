"""Portable open-source model hub, hardware fit scoring, and streaming GGUF downloader."""

from __future__ import annotations

import json
import os
import re
import shutil
import threading
import time
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import quote, urlparse

import requests

from helxai.core.hardware import classify_model_fit, detect_ram_info, get_hardware_profile

_HTTPS_SCHEME = "https"
_HTTP_SCHEME = "http"
_HF_HOST = "huggingface.co"
_DEFAULT_OLLAMA_HOST = "localhost:11434"
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
_FILENAME_RE = re.compile(r"^[A-Za-z0-9._-]+\.gguf$", re.IGNORECASE)

MODEL_CATALOG: Dict[str, Dict[str, object]] = {
    "lfm2.5-vl-1.6b": {
        "id": "lfm2.5-vl-1.6b",
        "name": "LFM2.5-VL 1.6B",
        "category": "mainstream",
        "repo": "LiquidAI/LFM2.5-VL-1.6B-GGUF",
        "filename": "LFM2.5-VL-1.6B-Q4_K_M.gguf",
        "size_bytes": 730_896_256,
        "size_gb": 0.7,
        "size_label": "~0.7 GB",
        "tier": "tiny",
        "context_window": 32768,
        "capabilities": {"tools": False, "vision": True, "fast": True, "coding": False, "reasoning": False, "cpu_friendly": True},
        "description": "Compact LiquidAI vision-language model for edge and CPU laptops.",
        "tag": "Tiny / Vision & Edge",
        "min_ram_gb": 4,
    },
    "lfm3-1.7b": {
        "id": "lfm3-1.7b",
        "name": "LFM3 1.7B",
        "category": "mainstream",
        "repo": "LiquidAI/LFM3-1.7B-GGUF",
        "filename": "LFM3-1.7B-Q4_K_M.gguf",
        "size_bytes": 1_150_000_000,
        "size_gb": 1.1,
        "size_label": "~1.1 GB",
        "tier": "tiny",
        "context_window": 32768,
        "capabilities": {"tools": True, "vision": False, "fast": True, "coding": False, "reasoning": False, "cpu_friendly": True},
        "description": "Ultra-light LiquidAI model built for fast CPU chat on 4-8 GB laptops.",
        "tag": "Lightweight / 4-8 GB RAM & CPU",
        "min_ram_gb": 4,
    },
    "lfm2.5-2.6b": {
        "id": "lfm2.5-2.6b",
        "name": "LFM2.5 2.6B",
        "category": "mainstream",
        "repo": "LiquidAI/LFM2.5-2.6B-GGUF",
        "filename": "LFM2.5-2.6B-Q4_K_M.gguf",
        "size_bytes": 1_750_000_000,
        "size_gb": 1.7,
        "size_label": "~1.7 GB",
        "tier": "tiny",
        "context_window": 32768,
        "capabilities": {"tools": True, "vision": False, "fast": True, "coding": False, "reasoning": True, "cpu_friendly": True},
        "description": "Balanced LiquidAI reasoning model with compact memory footprint.",
        "tag": "Recommended / 8 GB+ RAM or GPU",
        "min_ram_gb": 8,
    },
    "qwen2.5-3b": {
        "id": "qwen2.5-3b",
        "name": "Qwen2.5 3B Instruct",
        "category": "mainstream",
        "repo": "Qwen/Qwen2.5-3B-Instruct-GGUF",
        "filename": "qwen2.5-3b-instruct-q4_k_m.gguf",
        "size_bytes": 2_050_000_000,
        "size_gb": 2.0,
        "size_label": "~2.0 GB",
        "tier": "tiny",
        "context_window": 32768,
        "capabilities": {"tools": True, "vision": False, "fast": True, "coding": False, "reasoning": False, "cpu_friendly": True},
        "description": "Strong general-purpose 3B assistant with structured tool calling.",
        "tag": "Tiny / General & Tools",
        "min_ram_gb": 6,
    },
    "llama-3.2-3b": {
        "id": "llama-3.2-3b",
        "name": "Llama 3.2 3B Instruct",
        "category": "mainstream",
        "repo": "bartowski/Llama-3.2-3B-Instruct-GGUF",
        "filename": "Llama-3.2-3B-Instruct-Q4_K_M.gguf",
        "size_bytes": 2_020_000_000,
        "size_gb": 2.0,
        "size_label": "~2.0 GB",
        "tier": "tiny",
        "context_window": 131072,
        "capabilities": {"tools": True, "vision": False, "fast": True, "coding": False, "reasoning": False, "cpu_friendly": True},
        "description": "Fast everyday Meta Llama model with long context window.",
        "tag": "Tiny / Everyday Assistant",
        "min_ram_gb": 6,
    },
    "llama-3.2-3b-abliterated": {
        "id": "llama-3.2-3b-abliterated",
        "name": "Llama 3.2 3B Instruct Abliterated",
        "category": "unfiltered",
        "repo": "mradermacher/Llama-3.2-3B-Instruct-abliterated-GGUF",
        "filename": "Llama-3.2-3B-Instruct-abliterated.Q4_K_M.gguf",
        "size_bytes": 2_240_000_000,
        "size_gb": 2.2,
        "size_label": "~2.2 GB",
        "tier": "tiny",
        "context_window": 131072,
        "capabilities": {"tools": True, "vision": False, "fast": True, "coding": False, "reasoning": False, "cpu_friendly": True},
        "description": "Community abliterated Llama 3.2 3B build with reduced refusal tuning.",
        "tag": "Tiny / Unfiltered",
        "min_ram_gb": 6,
    },
    "phi-4-mini": {
        "id": "phi-4-mini",
        "name": "Phi-4 Mini Instruct",
        "category": "mainstream",
        "repo": "bartowski/microsoft_Phi-4-mini-instruct-GGUF",
        "filename": "microsoft_Phi-4-mini-instruct-Q4_K_M.gguf",
        "size_bytes": 2_500_000_000,
        "size_gb": 2.5,
        "size_label": "~2.5 GB",
        "tier": "tiny",
        "context_window": 131072,
        "capabilities": {"tools": True, "vision": False, "fast": True, "coding": True, "reasoning": True, "cpu_friendly": True},
        "description": "Compact Microsoft model tuned for math, logic, and instruction following.",
        "tag": "Tiny / Math & Logic",
        "min_ram_gb": 6,
    },
    "qwen3-4b": {
        "id": "qwen3-4b",
        "name": "Qwen3 4B",
        "category": "mainstream",
        "repo": "Qwen/Qwen3-4B-GGUF",
        "filename": "Qwen3-4B-Q4_K_M.gguf",
        "size_bytes": 2_500_000_000,
        "size_gb": 2.5,
        "size_label": "~2.5 GB",
        "tier": "tiny",
        "context_window": 32768,
        "capabilities": {"tools": True, "vision": False, "fast": True, "coding": True, "reasoning": True, "cpu_friendly": True},
        "description": "Compact Qwen3 dense model supporting both thinking and fast reply modes.",
        "tag": "Tiny / Thinking & Tools",
        "min_ram_gb": 6,
    },
    "gemma-3-4b": {
        "id": "gemma-3-4b",
        "name": "Gemma 3 4B IT",
        "category": "mainstream",
        "repo": "bartowski/google_gemma-3-4b-it-GGUF",
        "filename": "google_gemma-3-4b-it-Q4_K_M.gguf",
        "size_bytes": 2_800_000_000,
        "size_gb": 2.8,
        "size_label": "~2.8 GB",
        "tier": "tiny",
        "context_window": 131072,
        "capabilities": {"tools": False, "vision": True, "fast": True, "coding": False, "reasoning": False, "cpu_friendly": True},
        "description": "Lightweight multimodal Gemma 3 model with strong writing quality.",
        "tag": "Tiny / Vision & Writing",
        "min_ram_gb": 8,
    },
    "mistral-7b": {
        "id": "mistral-7b",
        "name": "Mistral 7B Instruct v0.3",
        "category": "mainstream",
        "repo": "MaziyarPanahi/Mistral-7B-Instruct-v0.3-GGUF",
        "filename": "Mistral-7B-Instruct-v0.3.Q4_K_M.gguf",
        "size_bytes": 4_400_000_000,
        "size_gb": 4.4,
        "size_label": "~4.4 GB",
        "tier": "small",
        "context_window": 32768,
        "capabilities": {"tools": True, "vision": False, "fast": False, "coding": False, "reasoning": False, "cpu_friendly": False},
        "description": "Reliable Apache-2.0 7B model for drafting, summarization, and tool use.",
        "tag": "Small / 8-12 GB RAM or 6 GB VRAM",
        "min_ram_gb": 8,
    },
    "mistral-7b-abliterated": {
        "id": "mistral-7b-abliterated",
        "name": "Mistral 7B Instruct Abliterated",
        "category": "unfiltered",
        "repo": "mradermacher/Mistral-7B-Instruct-v0.3-abliterated-GGUF",
        "filename": "Mistral-7B-Instruct-v0.3-abliterated.Q4_K_M.gguf",
        "size_bytes": 4_500_000_000,
        "size_gb": 4.5,
        "size_label": "~4.5 GB",
        "tier": "small",
        "context_window": 32768,
        "capabilities": {"tools": True, "vision": False, "fast": False, "coding": False, "reasoning": False, "cpu_friendly": False},
        "description": "Community abliterated Mistral 7B v0.3 GGUF with native tool support.",
        "tag": "Small / Unfiltered",
        "min_ram_gb": 8,
    },
    "qwen2.5-7b": {
        "id": "qwen2.5-7b",
        "name": "Qwen2.5 7B Instruct",
        "category": "mainstream",
        "repo": "Qwen/Qwen2.5-7B-Instruct-GGUF",
        "filename": "qwen2.5-7b-instruct-q4_k_m.gguf",
        "size_bytes": 4_700_000_000,
        "size_gb": 4.7,
        "size_label": "~4.7 GB",
        "tier": "small",
        "context_window": 32768,
        "capabilities": {"tools": True, "vision": False, "fast": False, "coding": True, "reasoning": False, "cpu_friendly": False},
        "description": "High-accuracy 7B all-rounder for multilingual chat and structured JSON.",
        "tag": "Small / All-Rounder",
        "min_ram_gb": 10,
    },
    "qwen2.5-coder-7b": {
        "id": "qwen2.5-coder-7b",
        "name": "Qwen2.5 Coder 7B",
        "category": "mainstream",
        "repo": "Qwen/Qwen2.5-Coder-7B-Instruct-GGUF",
        "filename": "qwen2.5-coder-7b-instruct-q4_k_m.gguf",
        "size_bytes": 4_700_000_000,
        "size_gb": 4.7,
        "size_label": "~4.7 GB",
        "tier": "small",
        "context_window": 32768,
        "capabilities": {"tools": True, "vision": False, "fast": False, "coding": True, "reasoning": False, "cpu_friendly": False},
        "description": "Code-specialized 7B model for debugging, refactoring, and scripts.",
        "tag": "Small / Coding",
        "min_ram_gb": 10,
    },
    "deepseek-r1-7b": {
        "id": "deepseek-r1-7b",
        "name": "DeepSeek R1 Distill 7B",
        "category": "mainstream",
        "repo": "bartowski/DeepSeek-R1-Distill-Qwen-7B-GGUF",
        "filename": "DeepSeek-R1-Distill-Qwen-7B-Q4_K_M.gguf",
        "size_bytes": 4_700_000_000,
        "size_gb": 4.7,
        "size_label": "~4.7 GB",
        "tier": "small",
        "context_window": 32768,
        "capabilities": {"tools": False, "vision": False, "fast": False, "coding": True, "reasoning": True, "cpu_friendly": False},
        "description": "Step-by-step reasoning model with visible think traces.",
        "tag": "Small / Reasoning",
        "min_ram_gb": 10,
    },
    "qwen2.5-7b-abliterated": {
        "id": "qwen2.5-7b-abliterated",
        "name": "Qwen2.5 7B Instruct Abliterated",
        "category": "unfiltered",
        "repo": "mradermacher/Qwen2.5-7B-Instruct-abliterated-GGUF",
        "filename": "Qwen2.5-7B-Instruct-abliterated.Q4_K_M.gguf",
        "size_bytes": 4_680_000_000,
        "size_gb": 4.7,
        "size_label": "~4.7 GB",
        "tier": "small",
        "context_window": 32768,
        "capabilities": {"tools": True, "vision": False, "fast": False, "coding": True, "reasoning": False, "cpu_friendly": False},
        "description": "Community abliterated Qwen2.5 7B Instruct model for unrestricted local chat.",
        "tag": "Small / Unfiltered",
        "min_ram_gb": 10,
    },
    "llama-3.1-8b": {
        "id": "llama-3.1-8b",
        "name": "Llama 3.1 8B Instruct",
        "category": "mainstream",
        "repo": "bartowski/Meta-Llama-3.1-8B-Instruct-GGUF",
        "filename": "Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf",
        "size_bytes": 4_900_000_000,
        "size_gb": 4.9,
        "size_label": "~4.9 GB",
        "tier": "small",
        "context_window": 131072,
        "capabilities": {"tools": True, "vision": False, "fast": False, "coding": False, "reasoning": False, "cpu_friendly": False},
        "description": "Versatile 8B assistant with strong instruction and tool fidelity.",
        "tag": "Small / 8B Flagship",
        "min_ram_gb": 12,
    },
    "ministral-8b": {
        "id": "ministral-8b",
        "name": "Ministral 8B Instruct",
        "category": "mainstream",
        "repo": "bartowski/Ministral-8B-Instruct-2410-GGUF",
        "filename": "Ministral-8B-Instruct-2410-Q4_K_M.gguf",
        "size_bytes": 4_900_000_000,
        "size_gb": 4.9,
        "size_label": "~4.9 GB",
        "tier": "small",
        "context_window": 131072,
        "capabilities": {"tools": True, "vision": False, "fast": True, "coding": False, "reasoning": False, "cpu_friendly": False},
        "description": "Fast Mistral 8B model optimized for edge inference and tool calling.",
        "tag": "Small / Fast Edge",
        "min_ram_gb": 10,
    },
    "dolphin-2.9.4-llama-3.1-8b": {
        "id": "dolphin-2.9.4-llama-3.1-8b",
        "name": "Dolphin 2.9.4 Llama 3.1 8B",
        "category": "unfiltered",
        "repo": "bartowski/dolphin-2.9.4-llama3.1-8b-GGUF",
        "filename": "dolphin-2.9.4-llama3.1-8b-Q4_K_M.gguf",
        "size_bytes": 4_920_000_000,
        "size_gb": 4.9,
        "size_label": "~4.9 GB",
        "tier": "small",
        "context_window": 131072,
        "capabilities": {"tools": True, "vision": False, "fast": False, "coding": True, "reasoning": False, "cpu_friendly": False},
        "description": "Uncensored Llama 3.1 8B fine-tune from the Dolphin 2.9.4 series.",
        "tag": "Small / Unfiltered",
        "min_ram_gb": 12,
    },
    "dolphin-3.0-llama-3.1-8b": {
        "id": "dolphin-3.0-llama-3.1-8b",
        "name": "Dolphin 3.0 Llama 3.1 8B",
        "category": "unfiltered",
        "repo": "bartowski/Dolphin3.0-Llama3.1-8B-GGUF",
        "filename": "Dolphin3.0-Llama3.1-8B-Q4_K_M.gguf",
        "size_bytes": 4_920_000_000,
        "size_gb": 4.9,
        "size_label": "~4.9 GB",
        "tier": "small",
        "context_window": 131072,
        "capabilities": {"tools": True, "vision": False, "fast": False, "coding": True, "reasoning": True, "cpu_friendly": False},
        "description": "General-purpose uncensored Dolphin 3.0 fine-tune with coding and tool support.",
        "tag": "Small / Unfiltered",
        "min_ram_gb": 12,
    },
    "hermes-3-llama-3.1-8b": {
        "id": "hermes-3-llama-3.1-8b",
        "name": "Hermes 3 Llama 3.1 8B",
        "category": "unfiltered",
        "repo": "bartowski/Hermes-3-Llama-3.1-8B-GGUF",
        "filename": "Hermes-3-Llama-3.1-8B-Q4_K_M.gguf",
        "size_bytes": 4_920_000_000,
        "size_gb": 4.9,
        "size_label": "~4.9 GB",
        "tier": "small",
        "context_window": 131072,
        "capabilities": {"tools": True, "vision": False, "fast": False, "coding": True, "reasoning": True, "cpu_friendly": False},
        "description": "Nous Research Hermes 3 generalist model built on Llama 3.1 8B with ChatML tool use.",
        "tag": "Small / Unfiltered",
        "min_ram_gb": 12,
    },
    "lfm2.5-8b-a1b": {
        "id": "lfm2.5-8b-a1b",
        "name": "LFM2.5-8B-A1B",
        "category": "mainstream",
        "repo": "LiquidAI/LFM2.5-8B-A1B-GGUF",
        "filename": "LFM2.5-8B-A1B-Q4_K_M.gguf",
        "size_bytes": 5_000_000_000,
        "size_gb": 5.0,
        "size_label": "~5.0 GB",
        "tier": "small",
        "context_window": 32768,
        "capabilities": {"tools": True, "vision": False, "fast": True, "coding": False, "reasoning": True, "cpu_friendly": True},
        "description": "Sparse MoE LiquidAI model with 1B active parameters for high speed on CPU or GPU.",
        "tag": "Small / Fast MoE",
        "min_ram_gb": 10,
    },
    "qwen3-8b": {
        "id": "qwen3-8b",
        "name": "Qwen3 8B",
        "category": "mainstream",
        "repo": "Qwen/Qwen3-8B-GGUF",
        "filename": "Qwen3-8B-Q4_K_M.gguf",
        "size_bytes": 5_030_000_000,
        "size_gb": 5.0,
        "size_label": "~5.0 GB",
        "tier": "small",
        "context_window": 32768,
        "capabilities": {"tools": True, "vision": False, "fast": False, "coding": True, "reasoning": True, "cpu_friendly": False},
        "description": "All-round Qwen3 8B model with switchable thinking traces and strong coding.",
        "tag": "Small / Thinking & Coding",
        "min_ram_gb": 12,
    },
    "gemma-3-12b": {
        "id": "gemma-3-12b",
        "name": "Gemma 3 12B IT",
        "category": "mainstream",
        "repo": "bartowski/google_gemma-3-12b-it-GGUF",
        "filename": "google_gemma-3-12b-it-Q4_K_M.gguf",
        "size_bytes": 7_300_000_000,
        "size_gb": 7.3,
        "size_label": "~7.3 GB",
        "tier": "small",
        "context_window": 131072,
        "capabilities": {"tools": False, "vision": True, "fast": False, "coding": False, "reasoning": False, "cpu_friendly": False},
        "description": "Higher-capacity Gemma 3 model for nuanced writing and vision tasks.",
        "tag": "Small / 12 GB+ VRAM or 16 GB RAM",
        "min_ram_gb": 16,
    },
    "qwen2.5-14b": {
        "id": "qwen2.5-14b",
        "name": "Qwen2.5 14B Instruct",
        "category": "mainstream",
        "repo": "Qwen/Qwen2.5-14B-Instruct-GGUF",
        "filename": "qwen2.5-14b-instruct-q4_k_m.gguf",
        "size_bytes": 9_000_000_000,
        "size_gb": 9.0,
        "size_label": "~9.0 GB",
        "tier": "small",
        "context_window": 32768,
        "capabilities": {"tools": True, "vision": False, "fast": False, "coding": True, "reasoning": True, "cpu_friendly": False},
        "description": "High-quality 14B model for complex coding, reasoning, and tool workflows.",
        "tag": "Small / 12 GB+ VRAM or 16 GB RAM",
        "min_ram_gb": 16,
    },
    "qwen2.5-14b-abliterated": {
        "id": "qwen2.5-14b-abliterated",
        "name": "Qwen2.5 14B Instruct Abliterated",
        "category": "unfiltered",
        "repo": "mradermacher/Qwen2.5-14B-Instruct-abliterated-GGUF",
        "filename": "Qwen2.5-14B-Instruct-abliterated.Q4_K_M.gguf",
        "size_bytes": 8_990_000_000,
        "size_gb": 9.0,
        "size_label": "~9.0 GB",
        "tier": "small",
        "context_window": 32768,
        "capabilities": {"tools": True, "vision": False, "fast": False, "coding": True, "reasoning": True, "cpu_friendly": False},
        "description": "Community abliterated Qwen2.5 14B model for uncensored reasoning and code.",
        "tag": "Small / Unfiltered",
        "min_ram_gb": 16,
    },
    "phi-4-14b": {
        "id": "phi-4-14b",
        "name": "Phi-4 14B",
        "category": "mainstream",
        "repo": "bartowski/phi-4-GGUF",
        "filename": "phi-4-Q4_K_M.gguf",
        "size_bytes": 9_100_000_000,
        "size_gb": 9.1,
        "size_label": "~9.1 GB",
        "tier": "small",
        "context_window": 16384,
        "capabilities": {"tools": False, "vision": False, "fast": False, "coding": True, "reasoning": True, "cpu_friendly": False},
        "description": "Microsoft 14B model excelling at STEM reasoning and structured synthesis.",
        "tag": "Small / STEM & Reasoning",
        "min_ram_gb": 16,
    },
    "qwen3-14b": {
        "id": "qwen3-14b",
        "name": "Qwen3 14B",
        "category": "mainstream",
        "repo": "Qwen/Qwen3-14B-GGUF",
        "filename": "Qwen3-14B-Q4_K_M.gguf",
        "size_bytes": 9_280_000_000,
        "size_gb": 9.3,
        "size_label": "~9.3 GB",
        "tier": "small",
        "context_window": 32768,
        "capabilities": {"tools": True, "vision": False, "fast": False, "coding": True, "reasoning": True, "cpu_friendly": False},
        "description": "High-capacity Qwen3 14B model with reasoning traces and structured tool use.",
        "tag": "Small / 12-16 GB VRAM or 24 GB RAM",
        "min_ram_gb": 16,
    },
    "deepseek-r1-14b": {
        "id": "deepseek-r1-14b",
        "name": "DeepSeek R1 Distill 14B",
        "category": "mainstream",
        "repo": "bartowski/DeepSeek-R1-Distill-Qwen-14B-GGUF",
        "filename": "DeepSeek-R1-Distill-Qwen-14B-Q5_K_M.gguf",
        "size_bytes": 11_200_000_000,
        "size_gb": 11.2,
        "size_label": "~11.2 GB",
        "tier": "medium",
        "context_window": 32768,
        "capabilities": {"tools": False, "vision": False, "fast": False, "coding": True, "reasoning": True, "cpu_friendly": False},
        "description": "Stronger 14B reasoning model for complex analysis and math.",
        "tag": "Medium / 16 GB VRAM or 24 GB RAM",
        "min_ram_gb": 24,
    },
    "mistral-small-24b": {
        "id": "mistral-small-24b",
        "name": "Mistral Small 24B Instruct",
        "category": "mainstream",
        "repo": "bartowski/Mistral-Small-24B-Instruct-2501-GGUF",
        "filename": "Mistral-Small-24B-Instruct-2501-Q4_K_M.gguf",
        "size_bytes": 14_300_000_000,
        "size_gb": 14.3,
        "size_label": "~14.3 GB",
        "tier": "medium",
        "context_window": 32768,
        "capabilities": {"tools": True, "vision": False, "fast": False, "coding": True, "reasoning": False, "cpu_friendly": False},
        "description": "Latency-efficient 24B Mistral model with strong instruction and tool support.",
        "tag": "Medium / 16-24 GB VRAM or 24 GB RAM",
        "min_ram_gb": 24,
    },
    "devstral-small-24b": {
        "id": "devstral-small-24b",
        "name": "Devstral Small 24B",
        "category": "mainstream",
        "repo": "mistralai/Devstral-Small-2507_gguf",
        "filename": "Devstral-Small-2507-Q4_K_M.gguf",
        "size_bytes": 14_330_000_000,
        "size_gb": 14.3,
        "size_label": "~14.3 GB",
        "tier": "medium",
        "context_window": 131072,
        "capabilities": {"tools": True, "vision": False, "fast": False, "coding": True, "reasoning": True, "cpu_friendly": False},
        "description": "Mistral coding-agent 24B model built for repository inspection and edits.",
        "tag": "Medium / Coding Agent",
        "min_ram_gb": 24,
    },
    "gemma-3-27b": {
        "id": "gemma-3-27b",
        "name": "Gemma 3 27B IT",
        "category": "mainstream",
        "repo": "bartowski/google_gemma-3-27b-it-GGUF",
        "filename": "google_gemma-3-27b-it-Q4_K_M.gguf",
        "size_bytes": 16_500_000_000,
        "size_gb": 16.5,
        "size_label": "~16.5 GB",
        "tier": "medium",
        "context_window": 131072,
        "capabilities": {"tools": False, "vision": True, "fast": False, "coding": True, "reasoning": True, "cpu_friendly": False},
        "description": "Flagship multimodal Gemma 3 model for vision, writing, and long-context analysis.",
        "tag": "Medium / 24 GB VRAM or 32 GB RAM",
        "min_ram_gb": 32,
    },
    "qwen2.5-32b": {
        "id": "qwen2.5-32b",
        "name": "Qwen2.5 32B Instruct",
        "category": "mainstream",
        "repo": "Qwen/Qwen2.5-32B-Instruct-GGUF",
        "filename": "qwen2.5-32b-instruct-q4_k_m.gguf",
        "size_bytes": 21_500_000_000,
        "size_gb": 21.5,
        "size_label": "~21.5 GB",
        "tier": "big",
        "context_window": 32768,
        "capabilities": {"tools": True, "vision": False, "fast": False, "coding": True, "reasoning": True, "cpu_friendly": False},
        "description": "Workstation-class 32B model for demanding coding and synthesis.",
        "tag": "Big / 24 GB+ VRAM or 32 GB+ RAM",
        "min_ram_gb": 32,
    },
}


def validate_huggingface_gguf_url(url: str) -> str:
    """Validate that a download URL points strictly to a .gguf file on huggingface.co."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("Download URL must be a non-empty string")
    parsed = urlparse(url.strip())
    if parsed.scheme != _HTTPS_SCHEME:
        raise ValueError("Only HTTPS Hugging Face URLs are allowed")
    if parsed.netloc.lower() != _HF_HOST or parsed.username or parsed.password or parsed.port:
        raise ValueError("Downloads are restricted to huggingface.co")
    path = parsed.path or ""
    if ".." in path or "\\" in path or "\x00" in path:
        raise ValueError("Invalid path in download URL")
    parts = [part for part in path.split("/") if part]
    if len(parts) < 5 or parts[2] != "resolve":
        raise ValueError("URL must match huggingface.co/<owner>/<repo>/resolve/<rev>/<file>.gguf")
    filename = parts[-1]
    if not filename.lower().endswith(".gguf"):
        raise ValueError("Only .gguf model files are allowed")
    return url.strip()


def _build_hf_resolve_url(repo: str, filename: str) -> str:
    clean_repo = (repo or "").strip()
    clean_file = (filename or "").strip()
    if not _REPO_RE.match(clean_repo) or ".." in clean_repo:
        raise ValueError("Invalid Hugging Face repository identifier")
    if not _FILENAME_RE.match(clean_file) or ".." in clean_file:
        raise ValueError("Invalid GGUF filename")
    url = f"{_HTTPS_SCHEME}://{_HF_HOST}/{clean_repo}/resolve/main/{clean_file}"
    return validate_huggingface_gguf_url(url)


def _catalog_download_url(entry: Dict[str, object]) -> str:
    return _build_hf_resolve_url(str(entry["repo"]), str(entry["filename"]))


def get_models_dir(override: Optional[Path | str] = None) -> Path:
    if override is not None:
        return Path(override).expanduser().resolve()
    env_dir = os.getenv("HELX_MODELS_DIR", "").strip()
    if env_dir:
        return Path(env_dir).expanduser().resolve()
    if os.name == "nt":
        local_app_data = os.getenv("LOCALAPPDATA", "").strip()
        base = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
        return (base / "HelxAI" / "models").resolve()
    return (Path.home() / ".local" / "share" / "helxai" / "models").resolve()


def detect_host_ram_gb() -> float:
    return float(detect_ram_info()["total_gb"])


def recommend_model_id(ram_gb: Optional[float] = None) -> str:
    detected = detect_host_ram_gb() if ram_gb is None else float(ram_gb)
    return "lfm2.5-2.6b" if detected >= 8.0 else "lfm3-1.7b"


class ModelManager:
    """Manage curated and searched Hugging Face GGUF downloads and hardware fit scoring."""

    def __init__(self, models_dir: Optional[Path | str] = None) -> None:
        self._explicit_dir = models_dir
        self._lock = threading.RLock()
        self._cancel_event = threading.Event()
        self._worker_thread: Optional[threading.Thread] = None
        self._progress: Dict[str, object] = {
            "status": "idle",
            "model_id": None,
            "downloaded_bytes": 0,
            "total_bytes": 0,
            "percent": 0.0,
            "speed_bps": 0.0,
            "error": "",
        }

    @property
    def models_dir(self) -> Path:
        return get_models_dir(self._explicit_dir)

    @property
    def settings_path(self) -> Path:
        return self.models_dir / "settings.json"

    def _load_settings(self) -> Dict[str, object]:
        try:
            data = json.loads(self.settings_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _save_settings(self, data: Dict[str, object]) -> None:
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.settings_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    @property
    def local_models_path(self) -> Path:
        return self.models_dir / "local_models.json"

    def _load_local_models(self) -> List[Dict[str, object]]:
        try:
            raw = json.loads(self.local_models_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        items = raw.get("models") if isinstance(raw, dict) else raw
        if not isinstance(items, list):
            return []
        return [item for item in items if isinstance(item, dict) and item.get("id") and item.get("path")]

    def _save_local_models(self, items: List[Dict[str, object]]) -> None:
        self.models_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.local_models_path.with_name(self.local_models_path.name + ".tmp")
        tmp.write_text(json.dumps({"models": items}, indent=2), encoding="utf-8")
        os.replace(tmp, self.local_models_path)

    def _get_local_model_entry(self, model_id: str) -> Optional[Dict[str, object]]:
        for item in self._load_local_models():
            if item.get("id") == model_id:
                return item
        return None

    def import_local_gguf(
        self,
        file_path: str,
        display_name: Optional[str] = None,
    ) -> Dict[str, object]:
        """Register an existing local .gguf file in place without duplicating it."""
        if not isinstance(file_path, str) or not file_path.strip():
            raise ValueError("file_path must be a non-empty string")
        cleaned = file_path.strip().strip('"').strip("'")
        if "\x00" in cleaned:
            raise ValueError("file_path contains invalid characters")
        candidate = Path(cleaned).expanduser().resolve()
        if not candidate.exists():
            raise ValueError(f"GGUF file not found: {candidate}")
        if not candidate.is_file():
            raise ValueError(f"Path is not a regular file: {candidate}")
        if candidate.suffix.lower() != ".gguf":
            raise ValueError("Selected file must have a .gguf extension")
        try:
            with candidate.open("rb") as handle:
                handle.read(1)
        except OSError as error:
            raise ValueError(f"GGUF file is not readable: {error}") from error

        size_bytes = candidate.stat().st_size
        size_gb = round(size_bytes / (1024**3), 2)
        if size_gb <= 4.0:
            tier = "tiny"
        elif size_gb <= 10.0:
            tier = "small"
        elif size_gb <= 20.0:
            tier = "medium"
        else:
            tier = "big"

        name = (display_name or "").strip() or candidate.stem
        slug = re.sub(r"[^A-Za-z0-9._-]+", "-", name.lower()).strip("-_.")[:48] or "local-gguf"
        model_id = f"local:{slug}"

        items = self._load_local_models()
        existing_same_path = next(
            (item for item in items if str(item.get("path", "")).lower() == str(candidate).lower()),
            None,
        )
        if existing_same_path:
            model_id = str(existing_same_path["id"])
        else:
            existing_ids = {str(item.get("id")) for item in items}
            if model_id in existing_ids:
                suffix = 2
                while f"{model_id}-{suffix}" in existing_ids:
                    suffix += 1
                model_id = f"{model_id}-{suffix}"

        record: Dict[str, object] = {
            "id": model_id,
            "name": name,
            "path": str(candidate),
            "filename": candidate.name,
            "size_bytes": size_bytes,
            "size_gb": size_gb,
            "size_label": f"{size_gb:.2f} GB" if size_gb >= 0.01 else f"{max(1, size_bytes // 1024)} KB",
            "tier": tier,
            "context_window": 8192,
            "imported_at": time.time(),
        }
        updated = False
        for idx, item in enumerate(items):
            if item.get("id") == model_id:
                items[idx] = record
                updated = True
                break
        if not updated:
            items.append(record)
        self._save_local_models(items)

        status = self.get_status()
        status["imported_model"] = record
        return status

    def get_active_model(self) -> Optional[str]:
        settings = self._load_settings()
        if "active_model" in settings:
            active = settings.get("active_model")
            if not active:
                return None
            if isinstance(active, str):
                try:
                    if self.model_path(active).is_file():
                        return active
                except ValueError:
                    pass
        for model_id in MODEL_CATALOG:
            if self.model_path(model_id).exists():
                return model_id
        for item in self._load_local_models():
            if Path(str(item["path"])).is_file():
                return str(item["id"])
        return None

    def model_path(self, model_id: str) -> Path:
        if model_id in MODEL_CATALOG:
            filename = str(MODEL_CATALOG[model_id]["filename"])
            return self.models_dir / filename
        local_entry = self._get_local_model_entry(model_id)
        if local_entry:
            return Path(str(local_entry["path"])).resolve()
        raise ValueError(f"Unknown model_id: {model_id}")

    def _safe_target_path(self, filename: str) -> Path:
        if not _FILENAME_RE.match(filename) or ".." in filename:
            raise ValueError("Invalid GGUF filename")
        base_dir = self.models_dir.resolve()
        target = (base_dir / filename).resolve()
        if target.parent != base_dir:
            raise ValueError("Invalid target path outside models directory")
        return target

    def _check_free_space(self, required_bytes: int) -> None:
        if required_bytes <= 0:
            return
        probe = self.models_dir
        while not probe.exists() and probe.parent != probe:
            probe = probe.parent
        try:
            free_bytes = shutil.disk_usage(probe).free
        except OSError:
            return
        if free_bytes < required_bytes:
            free_gb = round(free_bytes / (1024**3), 2)
            req_gb = round(required_bytes / (1024**3), 2)
            raise ValueError(
                f"Insufficient disk space: {free_gb} GB free, {req_gb} GB required"
            )

    def get_status(self) -> Dict[str, object]:
        hardware = get_hardware_profile(self.models_dir)
        ram_gb = float(hardware["ram"]["total_gb"])
        recommended = recommend_model_id(ram_gb)
        active = self.get_active_model()
        entries = []
        for item in self._load_local_models():
            path = Path(str(item["path"]))
            installed = path.is_file()
            file_size = path.stat().st_size if installed else int(item.get("size_bytes") or 0)
            size_gb = round(file_size / (1024**3), 2)
            size_label = (
                f"{size_gb:.2f} GB"
                if size_gb >= 0.01
                else f"{max(1, file_size // 1024)} KB"
            )
            entries.append(
                {
                    "id": str(item["id"]),
                    "name": str(item.get("name") or path.stem),
                    "repo": "Local PC",
                    "filename": path.name,
                    "local_path": str(path),
                    "local_imported": True,
                    "size_bytes": file_size,
                    "size_gb": size_gb,
                    "size_label": size_label,
                    "category": str(item.get("category") or "mainstream"),
                    "tier": str(item.get("tier") or ("tiny" if size_gb <= 4.0 else "small")),
                    "context_window": int(item.get("context_window") or 8192),
                    "capabilities": {
                        "tools": True,
                        "vision": False,
                        "fast": size_gb <= 4.0,
                        "coding": "coder" in path.name.lower() or "code" in path.name.lower(),
                        "reasoning": "r1" in path.name.lower() or "reason" in path.name.lower(),
                        "cpu_friendly": size_gb <= 6.0,
                    },
                    "description": f"Imported from {path}",
                    "tag": "Local GGUF",
                    "installed": installed,
                    "file_size_bytes": file_size,
                    "recommended": False,
                    "active": str(item["id"]) == active,
                    "fit": classify_model_fit(size_gb, hardware),
                }
            )
        for model_id, meta in MODEL_CATALOG.items():
            path = self.model_path(model_id)
            installed = path.is_file()
            file_size = path.stat().st_size if installed else 0
            size_gb = float(meta["size_gb"])
            entries.append(
                {
                    "id": model_id,
                    "name": meta["name"],
                    "repo": meta["repo"],
                    "filename": meta["filename"],
                    "size_bytes": meta["size_bytes"],
                    "size_gb": size_gb,
                    "size_label": meta["size_label"],
                    "category": meta["category"],
                    "tier": meta["tier"],
                    "context_window": meta["context_window"],
                    "capabilities": dict(meta["capabilities"]),
                    "description": meta["description"],
                    "tag": meta["tag"],
                    "installed": installed,
                    "file_size_bytes": file_size,
                    "recommended": model_id == recommended,
                    "active": model_id == active,
                    "fit": classify_model_fit(size_gb, hardware),
                }
            )
        with self._lock:
            progress = dict(self._progress)
        return {
            "models_dir": str(self.models_dir),
            "ram_gb": ram_gb,
            "recommended_model": recommended,
            "active_model": active,
            "hardware": hardware,
            "models": entries,
            "download": progress,
        }

    def select_model(self, model_id: str) -> Dict[str, object]:
        if not isinstance(model_id, str) or (
            model_id not in MODEL_CATALOG and self._get_local_model_entry(model_id) is None
        ):
            raise ValueError("Invalid model_id")
        target = self.model_path(model_id)
        if not target.is_file():
            raise ValueError(f"Model '{model_id}' is not installed")
        settings = self._load_settings()
        settings["active_model"] = model_id
        self._save_settings(settings)
        return self.get_status()

    def unload_model(self) -> Dict[str, object]:
        settings = self._load_settings()
        settings["active_model"] = ""
        self._save_settings(settings)
        return self.get_status()

    def search_models(
        self,
        query: str = "",
        source: str = "huggingface",
        limit: int = 15,
    ) -> Dict[str, object]:
        """Search Hugging Face GGUF repositories or list local Ollama models."""
        clean_source = (source or "huggingface").strip().lower()
        clean_query = (query or "").strip()
        capped_limit = max(1, min(int(limit or 15), 25))

        if clean_source == "ollama":
            return self._search_ollama(clean_query)
        if clean_source != "huggingface":
            raise ValueError("source must be 'huggingface' or 'ollama'")
        return self._search_huggingface(clean_query, capped_limit)

    def _search_huggingface(self, query: str, limit: int) -> Dict[str, object]:
        api_url = f"{_HTTPS_SCHEME}://{_HF_HOST}/api/models"
        params = {
            "search": query,
            "filter": "gguf",
            "sort": "downloads",
            "direction": "-1",
            "limit": limit,
        }
        response = requests.get(api_url, params=params, timeout=10)
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, list):
            payload = []

        results: List[Dict[str, object]] = []
        for item in payload[:limit]:
            if not isinstance(item, dict):
                continue
            repo_id = str(item.get("id") or item.get("modelId") or "").strip()
            if not repo_id or not _REPO_RE.match(repo_id):
                continue
            siblings = item.get("siblings") or []
            gguf_files = [
                str(s.get("rfilename", ""))
                for s in siblings
                if isinstance(s, dict)
                and _FILENAME_RE.match(str(s.get("rfilename", "")))
            ]
            results.append(
                {
                    "id": repo_id,
                    "repo": repo_id,
                    "downloads": int(item.get("downloads") or 0),
                    "likes": int(item.get("likes") or 0),
                    "tags": list(item.get("tags") or [])[:8],
                    "gguf_files": gguf_files[:10],
                }
            )
        return {"source": "huggingface", "query": query, "results": results}

    def list_repo_gguf_files(self, repo_id: str) -> Dict[str, object]:
        """Fetch available .gguf filenames for a verified Hugging Face repository."""
        clean_repo = (repo_id or "").strip()
        if not _REPO_RE.match(clean_repo) or ".." in clean_repo:
            raise ValueError("Invalid Hugging Face repository identifier")
        encoded = quote(clean_repo, safe="/")
        api_url = f"{_HTTPS_SCHEME}://{_HF_HOST}/api/models/{encoded}"
        response = requests.get(api_url, timeout=10)
        response.raise_for_status()
        payload = response.json()
        siblings = payload.get("siblings") if isinstance(payload, dict) else []
        files = []
        for sibling in siblings or []:
            if not isinstance(sibling, dict):
                continue
            rfilename = str(sibling.get("rfilename", "")).strip()
            if _FILENAME_RE.match(rfilename):
                size_bytes = int(sibling.get("size") or 0)
                files.append(
                    {
                        "filename": rfilename,
                        "size_bytes": size_bytes,
                        "download_url": _build_hf_resolve_url(clean_repo, rfilename),
                    }
                )
        return {"repo": clean_repo, "files": files}

    def _search_ollama(self, query: str) -> Dict[str, object]:
        base_url = (
            os.getenv("OLLAMA_BASE_URL")
            or os.getenv("OLLAMA_URL")
            or f"{_HTTP_SCHEME}://{_DEFAULT_OLLAMA_HOST}"
        ).rstrip("/")
        try:
            response = requests.get(f"{base_url}/api/tags", timeout=3)
            response.raise_for_status()
            data = response.json()
        except Exception:
            return {"source": "ollama", "query": query, "available": False, "results": []}

        raw_models = data.get("models") if isinstance(data, dict) else []
        needle = query.lower()
        results = []
        for item in raw_models or []:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or item.get("model") or "").strip()
            if not name:
                continue
            if needle and needle not in name.lower():
                continue
            size_bytes = int(item.get("size") or 0)
            results.append(
                {
                    "id": name,
                    "name": name,
                    "size_bytes": size_bytes,
                    "size_gb": round(size_bytes / (1024**3), 2) if size_bytes else 0.0,
                    "installed": True,
                }
            )
        return {"source": "ollama", "query": query, "available": True, "results": results}

    def start_download(
        self,
        model_id: Optional[str] = None,
        repo: Optional[str] = None,
        filename: Optional[str] = None,
        expected_size_bytes: int = 0,
    ) -> Dict[str, object]:
        if isinstance(model_id, str) and model_id in MODEL_CATALOG:
            entry = dict(MODEL_CATALOG[model_id])
            target = self.model_path(model_id)
            download_url = _catalog_download_url(entry)
            required_bytes = int(entry["size_bytes"])
            resolved_id = model_id
        elif repo and filename:
            download_url = _build_hf_resolve_url(repo, filename)
            target = self._safe_target_path(filename.strip())
            required_bytes = max(0, int(expected_size_bytes or 0))
            resolved_id = f"{repo.strip()}/{filename.strip()}"
            entry = {
                "id": resolved_id,
                "repo": repo.strip(),
                "filename": filename.strip(),
                "size_bytes": required_bytes,
            }
        else:
            raise ValueError("Invalid model_id")

        with self._lock:
            if self._worker_thread and self._worker_thread.is_alive():
                raise RuntimeError("A model download is already in progress")

            if target.is_file():
                size = target.stat().st_size
                self._progress = {
                    "status": "completed",
                    "model_id": resolved_id,
                    "downloaded_bytes": size,
                    "total_bytes": size,
                    "percent": 100.0,
                    "speed_bps": 0.0,
                    "error": "",
                }
                return dict(self._progress)

            self._check_free_space(required_bytes)

            self._cancel_event.clear()
            self._progress = {
                "status": "downloading",
                "model_id": resolved_id,
                "downloaded_bytes": 0,
                "total_bytes": required_bytes,
                "percent": 0.0,
                "speed_bps": 0.0,
                "error": "",
            }
            self._worker_thread = threading.Thread(
                target=self._download_worker,
                args=(entry, target, download_url),
                daemon=True,
            )
            self._worker_thread.start()
            return dict(self._progress)

    def cancel_download(self) -> Dict[str, object]:
        with self._lock:
            self._cancel_event.set()
            if self._progress.get("status") == "downloading":
                self._progress["status"] = "cancelling"
            return dict(self._progress)

    def wait_for_download(self, timeout: float = 5.0) -> None:
        thread = self._worker_thread
        if thread is not None:
            thread.join(timeout=timeout)

    def _download_worker(
        self,
        entry: Dict[str, object],
        target: Path,
        download_url: str,
    ) -> None:
        model_id = str(entry["id"])
        url = validate_huggingface_gguf_url(download_url)
        self.models_dir.mkdir(parents=True, exist_ok=True)
        part_path = target.with_name(target.name + ".part")
        start_time = time.monotonic()
        downloaded = 0

        try:
            with requests.get(url, stream=True, timeout=30) as response:
                response.raise_for_status()
                header_len = response.headers.get("Content-Length")
                total_bytes = (
                    int(header_len)
                    if header_len and header_len.isdigit()
                    else int(entry.get("size_bytes") or 0)
                )

                with self._lock:
                    self._progress["total_bytes"] = total_bytes

                with open(part_path, "wb") as handle:
                    for chunk in response.iter_content(chunk_size=1024 * 64):
                        if self._cancel_event.is_set():
                            handle.close()
                            self._cleanup_part(part_path)
                            with self._lock:
                                self._progress.update(
                                    {
                                        "status": "cancelled",
                                        "speed_bps": 0.0,
                                        "error": "",
                                    }
                                )
                            return
                        if not chunk:
                            continue
                        handle.write(chunk)
                        downloaded += len(chunk)
                        elapsed = max(time.monotonic() - start_time, 1e-6)
                        percent = (
                            round((downloaded / total_bytes) * 100.0, 2)
                            if total_bytes > 0
                            else 0.0
                        )
                        with self._lock:
                            self._progress.update(
                                {
                                    "downloaded_bytes": downloaded,
                                    "total_bytes": total_bytes,
                                    "percent": min(percent, 100.0),
                                    "speed_bps": round(downloaded / elapsed, 1),
                                }
                            )

            if self._cancel_event.is_set():
                self._cleanup_part(part_path)
                with self._lock:
                    self._progress.update({"status": "cancelled", "speed_bps": 0.0, "error": ""})
                return

            os.replace(part_path, target)
            if model_id in MODEL_CATALOG:
                settings = self._load_settings()
                if not settings.get("active_model"):
                    settings["active_model"] = model_id
                    self._save_settings(settings)

            with self._lock:
                final_size = target.stat().st_size if target.exists() else downloaded
                self._progress.update(
                    {
                        "status": "completed",
                        "downloaded_bytes": final_size,
                        "total_bytes": final_size,
                        "percent": 100.0,
                        "speed_bps": 0.0,
                        "error": "",
                    }
                )
        except Exception as error:
            self._cleanup_part(part_path)
            with self._lock:
                self._progress.update(
                    {
                        "status": "error",
                        "speed_bps": 0.0,
                        "error": str(error),
                    }
                )

    @staticmethod
    def _cleanup_part(part_path: Path) -> None:
        try:
            if part_path.exists():
                part_path.unlink()
        except OSError:
            pass
