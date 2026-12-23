# edit.json

Paths are relative to the folder of `edit.json`. All times are seconds.

**With a `source`, scene times are times in the original recording**, the same clock as `words.json`. They stay right when cuts change. **Without a `source`, they are times in the finished video.** `reel.py check` prints the final times. `still --at` always uses finished-video time.

```json
{
 "source": "raw.mp4",
 "words": "words.json",
 "fps": 30,
 "framing": "fill",
 "focus": [0.5, 0.4],
 "segments": [[0.4, 6.2], [7.1, 15.0]],
 "brand": {"accent": "#FFB020", "on_accent": "#101828"},
 "captions": {"style": "box", "size": 78, "y": 0.72, "max_words": 4},
 "scenes": [
  {"type": "price", "mode": "panel", "start": 7.4, "end": 10.2, "name": "عصّارة TAHAT", "price": "4200 دج"}
 ],
 "intro": {"type": "image", "file": "thumb.jpg", "duration": 1.2},
 "outro": {"type": "cta", "duration": 3, "text": "اطلبها دروك", "sub": "الدفع عند الاستلام", "button": "soukbot.com"},
 "music": {"file": "music.mp3", "db": -6}
}
```
The prices above are examples. Use the real ones.

| Field | Meaning |
|---|---|
| `framing` | `fill` crops to vertical. `fit` keeps the whole picture on a blurred copy: use it for screen recordings |
| `focus` | Which part survives the crop, `[x, y]` from 0 to 1 |
| `segments` | Parts of the source to keep, in order |
| `brand` | `background`, `surface`, `text`, `muted`, `accent`, `on_accent`, `font_bold`, `font_regular` (paths to .ttf). Default font: Tajawal. The default colours are neutral placeholders: ask for the brand's colours once |
| `captions.style` | `box` (spoken word on a coloured box), `color` (spoken word coloured), `plain`, `none` |
| `captions.y` | Height of the captions, 0.15 to 0.80. Move it when it covers the face or the product |
| `music.db` | Level relative to the default bed. It ducks under speech by itself. `from` skips into the track |
| `voice_volume` | 1 is normal; 0 mutes the recording |

Final loudness is always set to about -14 LUFS.

## Scenes

Every scene has `type`, `start`, `end`. Scenes cannot overlap. Captions stay visible over scenes unless `"captions": false`.

| type | Required | Optional |
|---|---|---|
| `title` | `text` | `kicker`, `sub`, `image` |
| `bullets` | `items` | `title`, `numbered` |
| `price` | `price` | `name`, `old_price`, `note`, `image` |
| `compare` | `before`, `after` | `title` |
| `cta` | `text` | `sub`, `button`, `image` (logo) |
| `image` | `file` | `fit`: `cover` or `contain`, `focus`, `caption`, `zoom`: false |
| `clip` | `file` | `from`, `framing`, `focus`, `caption`, `sound`: 0 to 1 (silent by default) |
| `overlay` | `file` | `from`, `sound`. A transparent `.mov` or `.webm` played over the video: animations from `motion.md` |

`"mode": "panel"` puts a text scene in a card over the upper half of the video, so the speaker stays visible. Not available for `image`, `clip` and `overlay`.

`intro` and `outro` take any scene with a `duration` instead of `start` and `end`. They add time; they never cover speech.
