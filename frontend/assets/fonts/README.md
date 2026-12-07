# Offline fonts

Roboto Regular, Medium and Bold TTF files were copied unchanged from the installed
Flutter SDK's `bin/cache/artifacts/material_fonts`. Their Apache 2.0 licence is
included as `LICENSE.txt`.

The fallback Roboto v32 and Noto Sans Symbols v43 WOFF2 files use the exact public
Google Fonts resource paths observed during browser verification. Roboto uses the
included Apache licence; Noto Sans Symbols' SIL Open Font License is included as
`fallback/OFL-NotoSansSymbols.txt`, obtained from the Google Fonts source repository.

- [Roboto fallback source](https://fonts.gstatic.com/s/roboto/v32/KFOmCnqEu92Fr1Me4GZLCzYlKw.woff2)
- [Noto Sans Symbols source and licence](https://github.com/google/fonts/tree/main/ofl/notosanssymbols)

`web/flutter_bootstrap.js` routes fallback requests to these local assets. The VLM
API's browser policy denies external connections; unsupported glyphs do not authorize
remote font acquisition during private document processing.
