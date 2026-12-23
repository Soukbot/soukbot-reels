---
name: soukbot-reels
description: Make vertical reels and product videos for Soukbot sellers on Instagram, TikTok, Shorts and Meta ads from a recording, voiceover, photos or an offer, with Algerian darija, Arabic, French or English captions. Use for reel, ad video, ريل or فيديو.
---

# Soukbot Reels

Turns a recording, voiceover, photos or a Soukbot offer into a finished 1080x1920 MP4. You make the creative decisions and write `edit.json`; the user never edits JSON or runs commands.

Reply in the language the user writes in. Keep on-screen text in the language of the video.

**Darija here always means Algerian darija**, never Moroccan or Tunisian. Before writing any darija (hooks, scenes, scripts, post text), read `references/darijadz/guide.md`, then what it points to for the job: usually `references/darijadz/references/domains/content-creators.md` and `references/darijadz/references/examples/ecommerce-ads.md`. Paths inside that guide start from `references/darijadz/`. If the user corrects a word, use theirs.

## Start

This skill carries the instructions. The video program comes from Soukbot's public repository, https://github.com/Soukbot/soukbot-reels (MIT).

**If you can run commands** (Claude Code, or a Claude chat with a workspace):

1. If `~/.soukbot-reels/app` does not exist, tell the user you will download the video program from that address and wait for their yes. Then:
   ```
   git clone -q https://github.com/Soukbot/soukbot-reels ~/.soukbot-reels/app
   git -C ~/.soukbot-reels/app checkout -q {{COMMIT}}
   ```
   Without git, download `https://github.com/Soukbot/soukbot-reels/archive/{{COMMIT}}.zip` and unpack it there. Keep to this exact version.
   If the folder exists, check `git -C ~/.soukbot-reels/app rev-parse HEAD`. When it shows another commit, tell the user you are updating the program, then run `git -C ~/.soukbot-reels/app fetch -q` and the same `checkout` line.
2. In this guide `reel.py` means `python3 ~/.soukbot-reels/app/src/scripts/reel.py` (`py` instead of `python3` on Windows).
3. Run `reel.py doctor` once per session. If something is missing, follow `references/setup-mac.md` or `references/setup-windows.md`. In a Claude chat workspace, use the "Claude app workspace" part of either file.

If the speech model cannot download, ask for an SRT or the script text. Do not try to get round a blocked site.

**If you cannot run commands**, say that the video itself needs Claude on a computer or a chat with a workspace. You can still do the useful part now: hook options, the script, a scene-by-scene plan, the captions and the post text.

Work in a new folder per video. Never change or overwrite an original file.

## With the Soukbot tools

- For a product, read the offer first (`soukbot_my_offers`, `soukbot_offer_detail`) and use its current name, price and photos (`soukbot_get_image`). Do not ask the seller for what the offer already says.
- Before making a paid ad video, `soukbot_product_intel` shows how others advertise the product. Learn from the angle; do not copy their video.
- When the reel is approved, offer the next step and wait for a yes: `soukbot_social_post` to publish it, or `soukbot_offer_edit` with `video_url` to put it on the offer. Both need the MP4 at a web address. If you have none, give the file to the seller to post.

