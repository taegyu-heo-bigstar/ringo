# Mermaid diagram assets

Mermaid sources live under `sources/`. Markdown links to the source and embeds the matching PNG under `images/`. The Documentation links workflow checks local Markdown links. The Render Mermaid documentation workflow regenerates PNGs when diagram sources, renderer settings or renderer code change on `dev`. Edit the source files to update diagrams. The renderer uses Mermaid CLI 11.12.0, Node 22, and Noto CJK fonts, with a white background and 2× scale. New PNG links work after the first render.

Edit the .mmd source; new diagrams require a source and relative image/source links in the original Markdown. Remove the source and both links to delete a diagram; orphan PNGs are removed after a successful render. Do not use inline Mermaid fences. For local rendering install Node 22, Python 3.12, Git and fonts-noto-cjk, then run:

```sh
npm install --global @mermaid-js/mermaid-cli@11.12.0
python scripts/render-mermaid.py --check-links
python scripts/render-mermaid.py --jobs 2
```

[Link check workflow](../../.github/workflows/docs-links.yml) · [Render workflow](../../.github/workflows/render-mermaid.yml) · [Mermaid CLI](https://github.com/mermaid-js/mermaid-cli)

## 문서별 원본 (14개)

| 문서 | 도식 수 |
|---|---:|
| [CLASS.md](../CLASS.md) | 2 |
| [CRYPTO.md](../CRYPTO.md) | 2 |
| [DEPLOYMENT.md](../DEPLOYMENT.md) | 1 |
| [WINDOWS-WEBCAM.ko.md](../WINDOWS-WEBCAM.ko.md) | 1 |
| [ERD.md](../ERD.md) | 1 |
| [SDS.md](../SDS.md) | 4 |
| [SEQUENCE.md](../SEQUENCE.md) | 2 |
| [UID.md](../UID.md) | 1 |
