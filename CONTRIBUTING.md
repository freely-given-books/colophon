# Contributing to colophon

colophon is the pipeline that turns early printed texts into the editions of
[Freely Given Books](https://github.com/freely-given-books/books). To fix a book or
translate one you do not need to fork it: see that repository's `CONTRIBUTING.md` and
`TRANSLATING.md`. This page is for changes to the tools themselves.

Everything here is under [CC0 1.0](LICENSE). By opening a pull request you say that the
work is yours to give and that you give it under CC0.

## Set up

colophon works inside a checkout of the books, as its `colophon/` submodule. Fork this
repository, then:

```sh
git clone --recursive https://github.com/freely-given-books/books.git
cd books/colophon
git remote add mine https://github.com/YOUR-NAME/colophon.git
git fetch origin && git switch -c my-change origin/main
```

You need git, [uv](https://docs.astral.sh/uv/) and [Typst](https://typst.app). `README.md`
says how the parts fit together, `CLAUDE.md` holds the working notes, and each script
says at its top what it does.

## Before you open a pull request

From the books folder:

```sh
uv run --project colophon --group dev pytest -q colophon/tests
./fgb check --all
```

`check --all` rebuilds every book and must find each one exactly as it is committed. If your change
alters a book on purpose, say which and why. Add a test for what you change.
Leave the version number alone: it is set when the release is made. The same two checks
run on your pull request.

Open an issue first for anything large.

## Other languages

`translation.py` starts, checks and builds a book in another language, whichever it is.
Languages are data (`translation.toml` in the books repository), never code: if yours
needs something the tools cannot do, add it as a setting any language can use, with a
test that names none in particular (`xx`).
