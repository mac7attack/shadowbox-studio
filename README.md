# Shadowbox Studio

AI-powered web application for designing layered, Cricut-ready cardstock shadow boxes—powered by **Google Gemini (Nano Banana 2.1 & Gemini 4)** and a deterministic Python SVG geometry engine.

## Features
- **Nano Banana Papercut Art Generation**: Generates flat, posterized multi-layer papercut illustrations matched to your box aspect ratio, automatically quantized and traced (`vtracer`) into clean, single-piece cuttable layers.
- **Conversational Revisions**: Refine generated artwork turn-by-turn without starting over, with built-in Undo.
- **Photo-to-Shadowbox**: Upload a photo and either restyle it into crisp papercut layers via Nano Banana or directly vector-trace it offline.
- **Vector AI & Offline Starter Presets**: Generate structured parametric scenes with Gemini 4 or customize built-in multi-layer templates offline.
- **Automated Gemini Vision QA**: Inspects rendered stacked previews for depth separation, fragile bridges, and balance, offering one-click revision prompts.
- **Deterministic Cricut Engine (`shapely` + `fonttools`)**:
  - TrueType welded & bridged vector text (`Great Vibes`, `Pacifico`, `Playfair Display`, `Montserrat`, `Allerta Stencil`).
  - Automatic floating-island bridging so every layer cuts as one connected cardstock piece.
  - Auto-placed stencil layer numbers (1 to N−1) hidden behind a solid top layer.
  - Optional rectangular, square, oval, or circle photo windows (flat or stepped).
  - Real-time validation for mat limits (`11.5 × 11.5 in`), stack depth, thin cuts, node counts, and spelling approval.
- **Built-in Field Help**: Every input includes a circular `?` help popover explaining its setting and Cricut cardstock best practices.
- **Ready-to-Cut Export**: Download individual layer SVGs, `combined.svg` (with 1 in scale square), calibration test cut (`test-cut-6x5.svg`), or a full `.zip` bundle (`layer-1..N.svg`, `combined.svg`, `preview.png`, `check.png`, `notes.md`, `design.json`).

## Quick Start (Docker Compose)

1. Copy `.env.example` to `.env` and add your `GEMINI_API_KEY` (and optional `APP_PASSWORD`):
   ```bash
   cp .env.example .env
   ```
2. Build and start the container:
   ```bash
   docker compose up -d --build
   ```
3. Open `http://localhost:8085` (or `http://<your-host-ip>:8085` from another computer on your network).

## Environment Variables

| Variable | Required | Default | Description |
| :--- | :---: | :--- | :--- |
| `GEMINI_API_KEY` | For AI | *(empty)* | Google AI Studio API key for Nano Banana & Gemini 4 |
| `APP_PASSWORD` | No | *(empty)* | If set, locks the studio behind a password login screen |
| `GEMINI_IMAGE_MODEL` | No | `gemini-nano-banana-2.1` | Image generation/editing model (`gemini-3-pro-image`, `gemini-3.1-flash-lite-image`) |
| `GEMINI_TEXT_MODEL` | No | `gemini-4-hydrogen` | Reasoning/Vision QA model (`gemini-4-argon`, `gemini-4-neon`) |
| `PORT` | No | `8085` | Host port mapped to container port `8000` |

## Accessing from Another Computer
- **Local Network (LAN)**: Allow TCP port `8085` in Windows Defender Firewall (Private profile) and visit `http://<host-lan-ip>:8085`.
- **Remote / Internet**: Place behind Tailscale or a Cloudflare Tunnel with `APP_PASSWORD` enabled in `.env`.
