# Song Dougong Construction Proof Site

This is the deployment wrapper for the repository's procedural Song-dynasty
dougong viewer. It packages the audited canonical four- through eight-puzuo
assemblies as an interactive static proof site.

## Capability boundary

- The deployed site supports component inspection, contact and joint evidence,
  exploded/reassembled playback, assembly guidance, and all canonical datasets.
- Custom generation is deliberately disabled on static hosting because every
  proposal must pass the Python solid-contact and swept-path audit. The viewer
  reports this boundary instead of pretending an unaudited browser-only build is
  valid.
- Run `python tools/serve.py` from the repository root for the complete custom
  generator and strict/unsafe gate.

## Commands

```text
npm run dev
npm test
npm run build
```

`predev` and `prebuild` copy `../viewer` into the ignored
`public/viewer/` staging directory. The canonical viewer therefore remains the
single source of truth; do not hand-edit the staged copy.

The site root redirects to `/viewer/`. `/api/health` advertises the static
capability boundary so the same viewer can enable its custom-build control only
when it is served by the repository's Python service.
