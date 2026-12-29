# The Tsootr website

The pages of tsootr.org: the homepage, [the book](https://github.com/tsootr/book), [the reference](https://github.com/tsootr/lang/blob/main/docs/reference/README.md), [the standard library](https://github.com/tsootr/lang/blob/main/docs/std/README.md) and [the examples](https://github.com/tsootr/examples). They are plain HTML files. Open `index.html` to read them; no server is needed.

## Changing it

Don't edit the HTML files: they are generated. The texts come from the repositories above, and the design is in `src/`.

| File | What is in it |
|---|---|
| `src/build.py` | the generator, and the landing pages |
| `src/home.py` | the homepage |
| `src/parts.py` | the drawings, the code samples and the highlighting of Tsootr |
| `src/style.css`, `src/site.js` | copied to `assets/`, with a version in the name so that caches never serve an old one |
| `src/art/` | the mascot and the logo |
| `src/built-modules.txt` | the modules of the standard library that the compiler includes |

The generator needs Python and `markdown-it-py`, and these repositories in folders beside this one: `book`, `lang`, `examples` and `bootstrap`.

```console
$ pip install markdown-it-py
$ python3 src/build.py                    # writes every page
$ python3 src/build.py --check-modules    # asks the compiler which modules exist, then builds
```

`--check-modules` needs a built compiler in `../bootstrap/target/debug/tsootr`.

## Hosting

[Railway](https://railway.com) serves this folder as it is, as a static site, at tsootr.org. The generator doesn't run there, so commit the pages that it writes.

When `src/style.css` or `src/site.js` changes, push the new files in `assets/` first, and the pages once those are deployed. The caches keep a "not found" answer too, so a page that arrives before its stylesheet could stay without it.

## Licence

[MIT](LICENSE-MIT) or [Apache 2.0](LICENSE-APACHE), as you choose. The fonts in `assets/fonts/`, Familjen Grotesk and Geist Mono, are under the [SIL Open Font License](assets/fonts/OFL-familjen-grotesk.txt).
