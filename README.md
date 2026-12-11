# CALC Translation

[**Desktop App**](https://github.com/jcarpenter-uam/calc-translation-desktop) | [**Deployment Guide**](./HOW-TO.md)

## About This Project

This project is a comprehensive real-time transcription and translation platform designed to bridge communication gaps in meetings. Unlike traditional bots, it integrates directly with data streams to provide low-latency, accurate captions in multiple languages.

## Features

- **Dual Operation Modes:**
  - **Zoom Integration:** Receives meeting audio through Zoom RTMS without a bot participant. The Python RTMS bridge and FastAPI server share one application container.
  - **Standalone Mode:** Allows hosts to stream audio directly from their local microphone, making it perfect for in-person presentations or non-Zoom calls.
- **Smart Backfill:** Utilizing Alibaba's Qwen LLM, the system instantly translates the entire session history when a user joins late or switches their target language, ensuring no context is lost.
- **AI Summaries:** Using the meeting transcript a meeting summary is emailed to each meeting attendee at the end of a meeting.
- **Calendar Sync:** Integrates with Microsoft 365 to automatically fetch upcoming meetings and generate one-click join links.
- **Redis-Backed Stateless Runtime:** Transcript history is stored in Redis, session events/control use Redis Pub/Sub for cross-instance coordination, and receiver ownership uses Redis leases for failover.

## How It Works

Zoom RTMS or a standalone microphone sends audio to FastAPI, which uses Soniox
to produce live captions. Redis coordinates viewer delivery and transcript
replay. After a meeting, the app exports WebVTT and can email localized
summaries and transcripts.

See [HOW-TO.md](HOW-TO.md) for deployment and live acceptance, or
[AGENTS.md](AGENTS.md) for repository structure and development guidance.
