# Genre is a dimension separate from material type

A material has a **genre** — one of `technical`, `nonfiction`, `math`, `language`, `paper` — stored in its `source.md` and independent of its **type** (book, repo, web, topic). Genre profiles under `references/genres/` decide what points are extracted, how units are taught and exercised, how quizzes are shaped and what cards are made (for example math exercises with hints, language guided reading with two-way vocabulary cards, and critique-style paper quizzes). Import refuses literary works, comics, audio/video, txt/Word/mobi and vertical books rather than accepting them and handling them badly. Existing materials without a genre are treated as undeclared and have one assigned when next used, without blocking.

## Considered Options

- Split types into subtypes such as `book-math`: multiplies the four type profiles and mixes citation/import rules with teaching form; rejected.
- Keep type profiles alone and add genre rules inside each: genre-specific behavior would be duplicated across types and harder to evolve; rejected.

## Consequences

- Genre applies to all four types; `source.md` gains a `genre:` key and existing materials need lazy backfill.
- The workspace contract version bumps to 3 for the genre, teaching-record and quiz-record format changes.
- Adding a genre means adding one profile and tests; unsupported literary/media forms are refused at import with an explicit message.
