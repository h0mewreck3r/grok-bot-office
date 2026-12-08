# three.js 0.187.0

Vendored so the office page does not call a CDN.

- `three.module.min.js` and `three.core.min.js` are the minified builds from the `three@0.187.0` package.
- The module file normally imports `./three.core.js`. In this folder that import points at `./three.core.min.js`. No other library code is changed.
- License: MIT. Copyright 2010-2026 three.js authors. Full text in `LICENSE`.
- Upstream: https://github.com/mrdoob/three.js

The name `SpotLight` appears in this library. It is a three.js light class, not a bot.
