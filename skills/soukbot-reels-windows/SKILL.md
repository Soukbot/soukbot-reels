---
name: soukbot-reels-windows
description: Make vertical reels on Windows for Instagram, TikTok, Shorts and Meta ads from a recording, voiceover, photos or text, with captions (Algerian darija, Arabic, French, English) and HyperFrames or Remotion animation. Use for reel, product video, ريل or فيديو.
---

# Soukbot Reels for Windows

Turns a recording, voiceover, photos or plain text into a finished 1080x1920 MP4. One script does the work: `scripts/reel.py`. In this guide `reel.py` means `py scripts/reel.py`, with the full path to this skill's folder. You make the creative decisions and write `edit.json`; the user never edits JSON or runs commands.

Reply in the language the user writes in. Keep on-screen text in the language of the video.

**Darija here always means Algerian darija**, never Moroccan or Tunisian. Before writing any darija (hooks, scenes, scripts, post text), read `references/darijadz/guide.md`, then the examples it points to for the job: usually `references/darijadz/references/domains/content-creators.md` and `examples/ecommerce-ads.md`. If the user corrects a word, use theirs.

## Start

Run `reel.py doctor` once per session. If something is missing, follow `references/setup.md`.

- **Claude Code on Windows:** everything runs locally, speech recognition included.
- **Claude app:** work in the workspace on attached files. If the speech model cannot download, ask the user for an SRT or the script text, or for `huggingface.co` to be allowed. Do not try to get round the block.

Work in a new folder per video, for example `reels/tahat-juicer/`. Never change or overwrite an original file.

## Choose the route

| The user has | Route |
|---|---|
| A talking video or a screen recording | Steps 1 to 6 |
| A voiceover without picture | Same steps: give the audio file as the source, cover it with `image` and `clip` scenes |
| Only photos, clips or an offer | Skip steps 1 and 2. Write `edit.json` without `source`; scenes run back to back from 0 |

## Steps

1. **Transcribe.** `reel.py words VIDEO -o words.json --lang dz --prompt "Soukbot, TAHAT"`. Put product and brand names in the prompt. For French use `--lang fr`; for a real mix use `--lang auto`.
   Alternatives: `--srt FILE`, or `--script FILE` when the user has the exact text (timing is then estimated).
2. **Correct the words.** Speech recognition is weak on darija. Read every word, fix clear errors, and keep the darija exactly as spoken: do not turn it into standard Arabic or swap the speaker's words. Run `reel.py darija words.json`: a Moroccan or formal word there is often a recognition mistake (ديال for تاع, دابا for دروك), so check it with the user. Spell as in `references/darijadz/references/writing-system.md`. Words marked `unsure` need special care. Show the user the full text and list what you could not settle, prices and names first. Change only `text`, not the times. Set `"status": "reviewed"` after they confirm.
3. **Draft the cut.** `reel.py draft VIDEO --words words.json -o edit.json`. This removes long pauses and never cuts a word. Use `--pause 0.8` for a calm or story tone. Remove retakes or repeated sentences by editing `segments`, and tell the user which sentences went.
4. **Plan, then add scenes.** Read `references/edit.md` for the fields and `references/craft.md` for what makes a reel work. For each scene, know the one thing the viewer should understand. Leave the speaker on screen when no picture would explain it better.
   Use the built-in scenes first. When a moment needs real motion (moving words, a counting number, a growing chart, a logo, 3D), make it with an animation engine: read `references/motion.md`.
5. **Look before rendering.** For darija run `reel.py darija edit.json` and replace every HIGH word in text you wrote. Then `reel.py check edit.json`, then `reel.py still edit.json --at 1 --at 4.5 -o look.png` for the opening, each scene and one caption over the busiest picture. Open the images. Look for a covered face, a covered product, or cramped or wrong text. Fix every warning or say why it is acceptable.
6. **Render and verify.** `reel.py render edit.json -o NAME.mp4` (add `--draft` for a quick look), then `reel.py qa NAME.mp4` and open the contact sheet. Deliver the MP4 with the post text from `references/post-copy.md`.

You cannot hear the result. Say so, and ask the user to listen once with sound, naming the moments to check, such as cuts between sentences and music level.

## Rules

- **Facts come from the user or the live offer.** Never invent a price, discount, old price, stock count, delivery promise, review or result. When Soukbot tools are connected, read the offer for its current name, price and photos.
- **Show the real product.** Use the seller's own photos and clips. Never present an AI picture that looks different from what the buyer receives. For a hero image prefer the product in use.
- **Keep the speaker's meaning.** Do not reorder or trim sentences so they say something else.
- **Downloads.** `reel.py fetch URL -o clip.mp4 --rights "..."` is for the user's own videos or ones they have permission to use. Ask which it is; never guess the reason. Do not download other sellers' or creators' videos to reuse them in an ad. To learn from a competitor's video, watch and describe it instead.
- **People and music.** Use footage of people, and music, only when the user has the right to. If they supply no music, leave it out and mention that a sound can be added inside Instagram or TikTok.
- **Health and beauty products:** no medical claims, no before/after promise the user cannot prove. Meta often rejects these.
- **Posting is the user's action.** Do not publish or launch an ad unless they ask for that separately.

## Repeating a format

For a series, copy the last `edit.json` and keep `brand`, `captions`, `intro`, `outro` and `music`. Change only the content. Tutorial episodes normally use a landscape screen recording (`"framing": "fit"`), the custom thumbnail as `intro`, and the same music file each time.
