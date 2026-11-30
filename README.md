# Utsav Biswas — Photography Portfolio

This is a long-term free GitHub Pages photography portfolio and archive.

## Website architecture

The homepage is deliberately curated. It does not contain the complete photographic or activity collection.

- `index.html` — curated homepage
- `portfolio.html` — complete photography archive
- `activities.html` — complete activities/poster archive
- `about.html` — photographer page
- `contact.html` — contact page
- `css/style.css` — shared visual design
- `js/main.js` — homepage and archive logic
- `data/photos.js` — photography records and manual homepage selections
- `data/activities.js` — activity/poster records and homepage selections
- `data/image-manifest.js` — GENERATED list of resized images (do not edit by hand)
- `tools/build_images.py` — makes the resized images

## Images: originals stay out of this repo

The `images/` folder in this repo holds only resized WebP files
(`name-600.webp`, `name-1400.webp`, `name-2400.webp`, …). Keep your full-size
originals in a separate folder outside the repo, laid out like the paths in
the data files, e.g. `originals/images/portfolio/birds/birds-06.jpg`.

### Adding a photograph

1. Put the original in `originals/images/portfolio/<category>/` (outside the repo).
2. Add a record to `data/photos.js` with `file: "images/portfolio/<category>/<name>.jpg"`
   (the path of the original). Set `featured: true` to consider it for the homepage.
3. Run: `python tools/build_images.py PATH_TO/originals`
   (needs Python 3.8+ and `pip install pillow`).
4. Commit the new files in `images/` and the updated `data/image-manifest.js`.

Adding a poster to `data/activities.js` works the same way. The homepage
shows the first 4 photographs marked `featured: true` and up to 6 activities.

If you skip step 3, the site falls back to the original file path, which works
but is slow, so always run the script.

## Photo viewer and galleries

- Galleries use justified rows: every photograph keeps its own proportions and is never cropped.
  Row height is the `--row-h` value in `css/style.css` (section "JUSTIFIED GALLERIES").
- Clicking a photograph opens a lightbox (arrow keys, Esc, swipe on touch screens).
  The maximum size of the photograph is `--lb-max-h` / `--lb-max-w` (section "LIGHTBOX VIEWER").
- Every photograph has a direct link, for example
  `portfolio.html?category=Birds#birds-03`, where `birds-03` is its `id` in `data/photos.js`.

## Photography folders

```text
images/
└── portfolio/
    ├── birds/
    ├── mammals/
    ├── butterflies/
    ├── insects/
    ├── landscapes/
    ├── macro/
    └── night/
```
