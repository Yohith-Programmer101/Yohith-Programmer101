# Setup Guide — Aurora Wow Profile

This repository generates a watermark-free, dual-theme (**Aurora dark + crisp light**) GitHub profile `README.md` inspired by the GitSkins *Wow profile* layout, with **daily live auto-refresh** via GitHub Actions.

## 1. Add your own photo for the ASCII portrait
Drop your photo at **one** of these paths:
- `assets/portrait.png`
- `assets/portrait.jpg`
- `assets/portrait.jpeg`
- `assets/portrait.webp`

The generator automatically checks `assets/portrait.*` first and falls back to your GitHub avatar if no file is present. Push to `main` (or run `python scripts/generate_profile.py`) and the ASCII portrait in both dark and light hero cards updates automatically.

If you want to nudge the crop or contrast, tune these in `profile_config.json`:
- `portrait_crop_bias_y`: `0.0` (top) to `1.0` (bottom), default `0.22` (keeps faces centered)
- `portrait_contrast`: default `1.35`

## 2. Customize text, focus areas, repos, or socials
Edit `profile_config.json` anytime:
- `wordmark_lines`, `tagline`, `about_bio`, `about_subnote`
- `focus_items` (top 3 cards)
- `featured_repos` & `repo_overrides` (up to 4 repos for Constellation, Timeline, and Repo table)
- `socials` (`website`, `linkedin`, `x`, `email`, `youtube`, `instagram`)

## 3. Publish to your GitHub profile
1. On GitHub, create a **public repository** named exactly **`Yohith-Programmer101`** (same as your username).
2. Push this folder to the `main` branch.
3. Go to **Actions** → confirm **Update Aurora Profile README** is enabled (you can trigger it manually anytime via **Run workflow**).
4. Under **Settings → Actions → General → Workflow permissions**, ensure **Read and write permissions** is allowed so the bot can commit refreshed SVGs daily at `08:00 IST` (`02:30 UTC`).

## Run locally
```bash
pip install -r requirements.txt
python scripts/generate_profile.py
```
