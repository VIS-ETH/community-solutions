# Changelog

All changes to this project are documented here.

## v2027.01.p0

### Important for you

- Fix potential SVG cross-site scripting issue when open uploaded SVGs in a separate tab (!856) by Luca
- Fix potential client-side denial of service when a document with document type `__proto__` is created (!854) by Luca
- Replace `react-transition-group` with Mantine Transition (!841) by Burak
- Upgrade TypeScript to v6 and remove dependency `lodash-es` (!842) by Burak
- Update `react-image-crop` to v12 (!851, !852) by Renovate Bot and Luca
  - Cropping PDFs should be less buggy now
- Cleanup custom document types on document deletion (!853) by Luca

### Behind the scenes

- Unblock Renovate minor updates for OpenTelemetry, Django, and Python (!844, !847) by Burak
- Migrate to config v2 (!838) by Luca
- Rewrite links to Gitlab MRs and issues in changelog (!837) by Luca
- Upgrade dependencies (!830, !827, !839, !843, !845, !852, !855) by Renovate Bot, Burak, and Luca

Many thanks to contributors Burak and Luca.

## v2026.12.p0

### Important for you

- Mandates replace payments for oral exam transcripts (!771) by Jacques and Luca
  - Mandates are a promise to upload a transcript. In return, you get immediate access to that category.
  - This replaces the need for making a deposit.
  - :warning: Accounts with an overdue mandate are blocked until resolved.
- Resume reading an exam on the page where you left off (!823) by Ebruli
- New button to download only the selected solutions (!824, !825) by Theo
- Clearer file names for ZIP downloads (!821) by Theo
- Upload multiple document files at once, with drag and drop and batch Markdown file creation (!785) by Demir
- Clicking a vote button again now removes your vote (!819) by Ebruli
- The inactivity logout modal can now be dismissed (!826) by Ebruli
- More consistent error handling (!822) by Luca
- Improved category metadata editor (!798) by Luca
- Restored Mantine light variant colors (!807) by Burak
- Fixed downloads of files whose names need quoting (!831) by Luca
- Fewer unnecessary refetches when switching back to the tab (!829) by Luca

### Behind the scenes

- Branding is now configurable via `FRONTEND_BRANDING_URL` (!804) by Burak
  - :warning: This release deprecates `FRONTEND_GLOB_ID`. Please switch to `FRONTEND_BRANDING_URL`. \
    If your `FRONTEND_GLOB_ID` was `vseth-1116-vis`, your `FRONTEND_BRANDING_URL` should be `https://static.vseth.ethz.ch/assets/vseth-1116-vis/config.js`. Then you can remove `FRONTEND_GLOB_ID` from your config.
- Removed `FRONTEND_UNLOCK_DEPOSIT_NOTICE`, which is no longer used (!771) by Luca
- Handle unauthenticated requests in category endpoints (!833) by Luca
- Require login to list a category's exams (!834) by Luca
- Faster loading of answer sections with fewer database queries (!835) by Burak
- Removed ahooks in favor of Mantine hooks (!829) by Luca
- Rewrote the Answers, FAQ, Filestore, and Auth APIs to be OpenAPI-compliant (!767, !810, !816, !820) by Luca
- Use generated Category types and hooks in the frontend (!811, !816) by Luca
- Scope notification and document file lookups to their owner (!802) by Burak
- Custom Vite plugin for changelog parsing (!815) by Luca
- Enforce prettier / ruff formatting (!805) by Luca
- Fix ESLint warnings, enable more ESLint rules, and upgrade to ESLint 10 (!808) by Luca
- Remove dead code and unused dependencies (!808, !814) by Luca and Burak
- Upgrade Django to 6.0, Python to 3.14, Node.js to v26, gunicorn to v27 (!592, !817) by Luca
- Dockerignore unused files (!818) by Luca
- Dependency updates

Many thanks to first-time contributors Ebruli and Theo.

Many thanks to contributors Burak, Demir, Jacques, and Luca.

## v2026.11.p1

### Important for you

- Fixed an issue listing exams that could crash the frontend (!800)

### Behind the scenes

- Improved the typing of Django Models for a better dev experience (!799)

Many thanks to Luca.

## v2026.11.p0

### Important for you

- Fixed ZIP download hanging forever for documents without any files (!762)
- Logout requests now use POST, hardening against CSRF (!795)
- Fixed rendering of PDFs containing JBIG2 images (!776)
- Auth errors are now shown to you on the login callback instead of failing silently (!773)
- Feedback entries are now sorted correctly (!777)

### Behind the scenes

- Rewrote the Notifications, Payments, and Scoreboard APIs to be OpenAPI-compliant (!757, !759, !764)
- New Dockerfile and removed cinit (!742)
- Added backend tests and richer local test data (!755, !784)
- Local observability for development (!774)
- Migrate ahooks `useLocalStorageState` to Mantine `useLocalStorage` (!769)
- Dependency updates (many Renovate merges)

Many thanks to contributors Yuto, Luca, Jacques, Burak, and Junus.

## v2026.07.p1

### Fixed

- Hotfix for comment drafts not clearing after submission in v2026.07.p0 (!752)
- Fix incorrect order in which TAB key focuses elements on the homepage (!753)

## v2026.07.p0

### Things that affect you

- Answer and comment drafts are now saved in browser storage (!696)
- You can no longer flag your own answers (!704)
- Transcripts (and exams, for admins) can be uploaded directly to a course (!720)
- Removed the limit on uploadable file extensions (!709, !729)
- Ownership of document bundles can now be transferred between users (!172, !387, !708)
- You can now pin courses on the homepage (!725)
- Badges across the app are no longer bugged (!722, !738)
- "This answer may be AI-generated" only appears after 3 user reports (!703)
- Overhaul of how changelogs are displayed (!751)

### Behind the scenes

- Reduce initial JavaScript size slightly (!684, !733, !741)
- Improve developer local environment setup (!674, !698, !739)
- Adapt to VSETH authentication changes (!688)
- Upgrade Django from 4.1 to 5.2, Python from 3.9 to 3.12 (!685)
- Use ruff as the backend code formatter (!686, !689, !699)
- Fix storage filling up with unreferenced images (!667)
- Rewrote Documents API to be OpenAPI-compliant (!716, !728, !745)
- Improve unit test robustness (!700)
- Fix an instance of N+1 queries in backend SQL (!707)
- Autogenerate frontend code from backend contracts (!693, !710, !711)
- Clean up frontend code (!715, !717, !706, !723)
- Use the React Compiler for optimizations (!721)
- Improved URL generation when naming documents with umlauts (!730)
- Minor bug fixes (!726, !692, !734)

Many thanks to contributors Luca, Burak, Yuto, Jacques, Severin, Carole, and Demir.

## v2026.04.p0 - Coding Weekend!

### Added

- "What's New" page (!643)
- Display recently viewed exams on homepage (!668)
- Mark exams as 'Solved' for your own study (!669)
- Score percentiles in user profile page (!518)
- Marking answers as AI-generated for transparency (!626)
- Frontend support for embedding PDFs in markdown (!633)
- Page number input for long PDFs (!493)
- Admins can now reply to feedbacks by users (!661)
- More intelligent file extension renders for documents (!445)
- Delete exam button in modqueue (!652)
- Support for setting homeorg to something other than ethz.ch (!639)
- Support for .xlsx, .csv, .ods document formats (!628)

### Changed

- Upgrade Yarn from v1 to v4 (!636, !654)
- Upgrade react-router from v6 to v7 (!635)
- Upgrade UI library (Mantine) from v8 to v9 (!658)
- Upgrade dependencies: vite (!620), typescript (!631), pdfjs (!632), react-syntax-highlighter (!670), faro-react (!666)
- Rewrote Images API to be OpenAPI-compliant (!656)

### Fixed

- Annoying layout shift when cutting exams (!641)
- Pinch-zoom not working on mobile modals (!659)
- Syntax highlighting broken (!660)
- Tons of requests firing off in home page (!664)
- Overflowing text editor icons on mobile (!647)
- Various frontend linter warnings (!629, !630, !673)

Many thanks to contributors Luca, Yuto, Burak, Severin, Marius, Jacques, Metehan, Bogdan, Clemens, and Emily.

## v2026.03.p0

### Added

- Support for Typst files when uploading documents (!618)
- Auto-generated API documentation using Django Ninja (!614)
- Mermaid explanations in supported functions (!617)
- Backend support for official answers in exams (!429)
- Caching parts of the home page improving load times (!545)

### Changed

- Migrated Node LTS to v24 (!619)
- Migrated React Router to v6 (!579)
- Migrated ahooks to v2 (!615)

### Fixed

- Auth token flagged as expired before expiry time due to timezone offset handling (!612)
- Cannot select text from the source code of supported markdown functions (!616)
- List meta categories getting called separately for each meta category (!623)
- Failing to use refresh token due to not passing the scope variable to Keycloak (!624)

## Previous Changes

The changes before this point were not tagged and don't have a changelog. Check the commit history for more information.
