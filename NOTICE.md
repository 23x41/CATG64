# Notices

CATG64 is under the MIT license (see [LICENSE.md](LICENSE.md)), except:

- `lib/roots.aa`: the trusted root certificates are Mozilla's (from curl's
  `cacert.pem`, written out by `tools/mkroots.py`). The certificate data is
  under the [Mozilla Public License 2.0](https://www.mozilla.org/MPL/2.0/).
- `lib/font.bin`: the console font is converted by `tools/mkfont.py` from the
  Linux console font CyrKoi-VGA16 (the kbd package) and keeps that font's
  terms.
