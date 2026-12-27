# Web application

Next.js (App Router), React and TypeScript client for school admins, teachers and students. All
authorization and business rules are enforced by the backend: the web client is not a trusted
security boundary, and hiding a link or button is a convenience, never access control.

## Running it

```bash
# 1. The API (from backend/api), on port 8000:
uvicorn app.main:app --port 8000

# 2. The web app (from apps/web):
npm ci
npm run dev          # http://localhost:3000
```

The web server forwards `/api/*` to the API (`next.config.ts`). Set `API_ORIGIN` if the API isn't
on `http://localhost:8000`, for example `API_ORIGIN=https://api.example.org npm run start`.

Checks (the same ones CI runs, in `.github/workflows/web.yml`):

```bash
npm run lint
npm run typecheck
npm run build
```

## How it talks to the API

- **One origin.** The browser only calls this app's own origin (`/api/v1/...`). The web server
  forwards the request to the API, so the session cookie (`cbt_session`, HttpOnly, Secure,
  SameSite=Lax) is first-party and there is no cross-site traffic or CORS to configure. In
  production, run `next start` with `API_ORIGIN` set, or put both behind one reverse proxy.
- **Sessions.** `src/lib/session.tsx` reads `/auth/me` on load and after sign-in. The CSRF token
  the API returns is kept in memory only (never localStorage) and sent as `X-CSRF-Token` on every
  request that changes data (`src/lib/api.ts`).
- **Errors.** `api()` turns FastAPI's `{"detail": ...}` into an `ApiError` with a readable message.
  A 401 from any screen re-checks the session, which sends the person back to sign-in.
- **Security headers.** `next.config.ts` forbids framing (`frame-ancestors 'none'`,
  `X-Frame-Options: DENY`) and sets `nosniff` and `Referrer-Policy: same-origin`.

## Layout

| Path | What it is |
|---|---|
| `src/app/page.tsx` | The public landing page |
| `src/app/sign-in/` | Sign-in with school code, username and password (`?next=` returns you to the page you wanted) |
| `src/app/(school)/layout.tsx` | Everything signed-in: redirects to sign-in when there's no session, and wraps pages in `AppShell` |
| `src/app/(school)/dashboard/` | Greeting, your classes (`/me/classes`), and for admins a checklist of setup still to do |
| `src/app/(school)/account/` | Your details and changing your password |
| `src/app/(school)/school/` | School setup, for school admins only (the layout explains this to anyone else) |
| `src/app/(school)/(staff)/` | Screens for staff, school admins and teachers: the question bank (`/questions`), passages (`/passages`), exams (`/exams`, one exam at `/exams/view?id=…`), approvals (`/approvals`), an exam's results (`/exams/results?id=…`) and a marked script (`/exams/script?exam=…&attempt=…`). Students get an explanation instead |
| `src/app/(school)/(student)/` | Screens for students: their exams (`/my-exams`) and results (`/my-results`, one at `/my-results/view?exam=…`). Staff get an explanation instead |
| `src/app/(exam)/sit/` | Sitting an exam (`/sit?attempt=…`), outside the app shell so there's nothing to wander off to. Its own layout checks the person is a signed-in student |
| `src/app/integrations/` | A static design preview, not connected to the API yet |
| `src/components/AppShell.tsx` | Top bar, sign out, and role-based navigation (`src/lib/navigation.ts`) |
| `src/components/` | Shared pieces: `Modal` and `ConfirmModal`, `Loaded`/`ErrorAlert`/`Notice`, `SessionSelect`, `PasswordField`; `bank/` holds the question editor and other question bank pieces; `exams/` the exam settings fields, class picker and exam table |
| `src/lib/` | The API client (`api`, and `listAll` for every page of a listing), session context, `useApi` and `useLoader` (loading), `usePagedList` (newest-first lists with "Show more"), `useAction` (changes), shared types and helpers |

### School setup screens

| Screen | What admins do there |
|---|---|
| **School profile** (`/school/profile`) | The school's name, motto, address, phone and email, and its logo (upload, replace, remove), which the header and printed exam-code slips show |
| **Accounts** (`/school/accounts`) | Search and filter accounts; add one; manage one (details, exam coordinator, password, sign-in block, disable); import up to 200 from a CSV |
| **Sessions and terms** (`/school/calendar`) | Create sessions (the first becomes current), mark one current, edit and delete sessions and terms |
| **Classes** (`/school/classes`) | Class levels in order, and each level's arms per session; copy last session's arms into a new one |
| **Departments** (`/school/departments`) | Groups of subjects with an optional head of department, who approves teachers' exams in them; add, change (name, head, which subjects) and delete |
| **Subjects** (`/school/subjects`) | Subjects with codes, their department, the levels that take them, and their topics in order |
| **Enrolment** (`/school/enrolment`) | A class's students: add (search and pick), move to another arm, remove. **Upload class list** (`ClassListUpload.tsx`): a CSV or Excel file for the session, checked by the API, a preview of every row, then the import and a download of new students (with generated passwords, if asked) |
| **Teaching** (`/school/teaching`) | Assign a teacher to a class and subject (only subjects the class's level takes), filter and remove |
| **Integrations** (`/school/integrations`) | Connected school software (ADR 0008): register one with its permissions, issue and revoke API keys, disable it, read its activity. Each integration's **Webhooks** section (`Webhooks.tsx`) adds HTTPS addresses with the events to send, shows the signing secret once, sends a test event, lists recent deliveries with their result and sends one again, and makes a new secret |
| **Lab computers** (`/school/lab-computers`) | Computers where students sit exams without the internet (ADR 0007): register one over the internet with a one-time code (shown once with the school code), or by USB (upload the request file the lab app wrote, get back its setup file); rename and remove them; download the newest lab app installer when the server has one |

Choices worth knowing:

- **Passwords an admin sets** are shown in plain text, with a "Suggest" button that follows the API's own
  generator (`src/lib/passwords.ts`). After a password is set, it is shown once with the school code and
  username, then not again. Imports with generated passwords offer a CSV download of them and warn
  before the dialog closes without one.
- **CSV import** is parsed in the browser (`src/lib/csv.ts`) and previewed first. It accepts a header row in
  any column order, or no header in the order `username, name, role, email, password`. Downloaded files guard
  against spreadsheet formulas. Nothing is created unless every row is valid (the API's rule), and the API's
  row errors are shown against the row and username.
- **Selections are kept in the address** (`?session=…&arm=…`, `src/lib/useQueryParams.ts`), so a link or a
  reload opens the same class.
- **All-or-nothing errors** (`{"detail": {"message", "errors": [{row, message}]}}`) become an `ApiError` with
  `rows`, which `ErrorAlert` lists.

### Question bank screens

School admins can use every subject's question bank; teachers can use the subjects they're assigned to
teach, in any session (`useBankSubjects` in `src/lib/bank.ts` follows the API's rule, and the API checks
it again). The subject, topic, passage and active/archived filters are kept in the address.

| Screen | What staff do there |
|---|---|
| **Questions** (`/questions`) | List a subject's questions, newest first, by topic, passage or status; write questions of ten types (ADR 0006): multiple choice with one right answer or several, true/false, short answer (the answers to accept), number (the answer and a margin), essay (an optional marking guide), diagram labelling, matching (a shared answer bank, each answer used once and partial marks per correct pair) calculation (2 to 6 numeric steps with partial marks) and practical (a table of readings, then 2 to 8 parts answered as a short answer, a number with its unit, or in writing for a teacher, each with its own marks; the question is worth their total), with marks, difficulty, topics and an explanation; open one to see its answer key, edit it, see earlier versions, archive, restore or delete it |
| **Passages** (`/passages`) | List a subject's reading passages; add and edit them; see the questions about one and write more; archive, restore or delete |

Choices worth knowing:

- **Editing a question or passage saves a new version**; the editor says which, and earlier versions are
  listed under the item. Changing only a question's topics doesn't add a version. Saving with nothing
  changed is disabled.
- **The answer key is on screen.** These screens show the right answer and explanation, so they are for
  staff only. Nothing here is reused for students: their screens, built later, get their own components.
- **A question's passage is chosen when it's written** and can't change later (the API's rule). Writing a
  question from a passage fixes it; from the question bank it's a choice among the subject's active passages.
- **Closing an editor with unsaved changes asks first**, so pressing Escape doesn't lose a question.
- **Changes update the list in place** (`usePagedList`'s `replace` and `remove`), so archiving something on
  the third page doesn't send you back to the first.
- **The editor checks what the API would refuse** (a right answer chosen, options all different, an accepted
  answer given, the answer a number) and says so in its own words; the API checks again.
- **AI drafts can be any type** (ADR 0006, decision 7), and correcting one uses the same editor in draft
  mode, so a draft can become any type before it's approved.

### Learning materials and AI drafts

The same staff as the question bank (ADR 0004, ADR 0005). Both screens wait for work the API does in the
background, and update themselves while it runs (`usePolling` in `src/lib/materials.ts`).

| Screen | What staff do there |
|---|---|
| **Learning materials** (`/materials`) | List a subject's materials with their latest version's state and the version in use; upload a PDF, Word, PowerPoint, Excel, CSV or text file, or a photo (`upload` in `src/lib/api.ts` sends the form with the CSRF token); open one (`/materials/view?id=`) to see each version, read the text extracted page, slide or sheet by sheet (parts with no readable text are flagged, and text read by OCR shows how sure it was, with unsure parts marked as not used for AI drafts), acknowledge warnings, approve or reject it, retry a file that couldn't be read, download the original, upload a new version, edit its details and topics, archive, restore, or delete one never approved |
| **AI drafts** (`/drafting`) | Ask for questions on a subject's topics, documents and objective (types, how many, difficulty, marks), only once it has approved materials; follow each request (`/drafting/view?id=`) through to its report (what was used, why there may be fewer questions, usage and estimated cost); review each draft beside the evidence it quotes, with the source passage and the quote marked, and approve it into the bank, correct it (the bank's editor, in draft mode) or dismiss it; see the candidates that failed the checks with their reasons |

Choices worth knowing:

- **Evidence is shown, not summarised.** Each quote says whether it was found word for word, which document
  and page it's from, and opens the passage the model was given with the quote marked (`quoteRanges` in
  `src/lib/drafting.ts`, matching word by word as the server does).
- **Failed candidates can't be rescued here.** They show why they failed and have no actions; a teacher who
  disagrees writes the question in the bank by hand.
- **Corrections stay on the draft** until it's approved, and the draft says it was corrected after the
  checks ran. An approved AI question shows its evidence in the question bank.
- **Without a provider set up** on the server, asking for questions shows the API's "isn't set up" message.
  `AI_PROVIDER=fake` on the API gives mechanical questions for trying the screens without a key.

### Exam screens

Exams follow the API's workflow (ADR 0003, decision 10): a draft is prepared, submitted (which freezes
its paper), then published or sent back by an approver; a published exam can be withdrawn before it
opens, and copied into a new draft. Which buttons show comes from the exam's `allowed_actions`, which
the API works out for the signed-in person and checks again on every action.

| Screen | What staff do there |
|---|---|
| **Exams** (`/exams`) | Every exam you can see, newest first, by status and subject; start a **New exam** (subject, term, classes, times and settings) |
| **An exam** (`/exams/view?id=…`) | Its settings and classes (the author edits them while it's a draft); its **paper** with the answers, where the author adds questions and passages from the bank, reorders and removes them, and sees what stops it being submitted; submit, publish, send back with a note, withdraw with a reason, copy or delete; and, once published, **who has started** and, if it can be sat on lab computers, its **Lab computers** card |
| **Approvals** (`/approvals`) | For exam coordinators, school admins and heads of department: the exams waiting for them. The dashboard shows how many |
| **Results** (`/exams/results?id=…`) | Whether students can see them yet, how many written answers wait for a mark, and **Release results** once the exam has closed and nothing waits. A summary (students, handed in, didn't sit, average, highest, lowest), then two tabs: **Students** (each student's counted attempt, by class or by score, with what's left to mark, a CSV download and **Print score sheet**, which prints the students listed, in the order shown, with the school's name and logo; it says when it's provisional) and **Questions** (item analysis: the share who got each question right, or of the marks for written answers, and how many chose each option, in paper order or hardest first) |
| **Marking** (`/exams/marking?id=…&item=…`) | For exams with written answers (ADR 0006): the short-answer, number, essay and practical questions with how many answers wait; open one to read every student's answer beside the accepted answers or marking guide (a practical's answers part by part, beside what each part accepts), and give a mark out of the question's marks with a comment the student sees. Essays, and practicals with written parts, wait for a mark (a practical's mark is for the whole question); short answers and numbers were marked automatically and can be re-marked, for example to accept a spelling. Linked from the exam, its results and a waiting count |
| **A marked script** (`/exams/script?exam=…&attempt=…`) | One student's attempt in paper order, each question marked, with the right answer and their answer, written answers with the key or guide, and who marked them; the exam's teachers can mark written answers here too. Opened from a name in the results, in who has started or in marking |

Choices worth knowing:

- **The paper is the review.** A draft's paper shows the bank's latest versions; once submitted it's the
  frozen paper, exactly what students get, so approvers review it on the same page.
- **Classes**: the picker offers only classes at a level that takes the subject, in the term's session,
  and for teachers only those they teach the subject to. Once one is ticked, other levels are disabled,
  because an exam is for one level.
- **Times** are entered and shown in the browser's time zone and sent to the API with it.
- **Who has started** refreshes every 30 seconds while the exam is open (until closing plus its
  duration, the latest an attempt can end). It shows staff each attempt's progress and, once finished,
  its score; students see scores only through results.
- **Releasing results** is offered where the API's `allowed_actions` includes `release_results`: the
  exam has closed, its results wait for a teacher, and the person may release them (its author, its
  subject's teachers in its classes, or a school admin). It can't be taken back. The dashboard lists
  closed exams whose results are waiting.
- **Results count each student's latest finished attempt**, as the API does. Staff see scores and the
  answer key whether or not results are released; students see only what's released, never the key.
- **Item analysis names the options from the frozen paper**, which lists questions in the same order.
- **Marking** is open to the same people as releasing (the API's `can_mark` says so; exam coordinators who
  don't teach the exam can read but not mark), from the moment an attempt is handed in until results are
  released. Every mark is kept; marking again replaces the mark that counts. Results can't be released
  while an answer waits (the API refuses and says how many), and the API refuses an exam with essays (or
  practicals with written parts) set to show results at once, which the paper lists before it's submitted.
- **Lab computers** (ADR 0007). The exam's settings say whether it can be sat on lab computers (on by
  default) and whether they show scores straight away (only with results shown at once; the publish
  dialog warns that the answer key goes on lab computers, encrypted). On a published exam, the people who
  can release its results (`manage_offline` in `allowed_actions`) get:
  - **Exam codes**: for every student it's set for, or chosen students (a lost slip). Shown once, then
    printed as slips: the print stylesheet prints only the slips (`.print-slips` in `globals.css`).
    Making a code again replaces the old one, and the card warns which lab computers must download the
    exam again.
  - **Save the exam for USB**: the signed package as a JSON file, for labs that never go online.
  - **Upload results**: results files from lab computers (`{"format": "cbt-offline-results/1",
    "submissions": [...]}`, or a list of results), several at once. Each result comes back accepted, a
    conflict or rejected, with the reason and any clock flags; one already received is said so and
    counts once.
  - Everyone who can see the exam sees what was received, and **who has started** marks attempts sat
    on a lab computer. Files are read and written in the browser (`src/lib/offline.ts`); the API checks
    every signature.
- The page addresses an exam as `/exams/view?id=…` rather than a dynamic route, so the screens stay
  compatible with a static export for the desktop app.

### Student screens

| Screen | What students do there |
|---|---|
| **My exams** (`/my-exams`) | Their published exams, open now, coming up and done; start one after a short briefing (time, questions, instructions, how the clock works), carry on with one already started, or open its result. Checks again every minute, so an exam that opens appears |
| **Sitting** (`/sit?attempt=…`) | One question at a time, with its passage beside it, a numbered navigator showing what's answered, a countdown, and Hand in. Options to choose (tick boxes when several are right), a box for a word or a number, or a larger box with a word count for an essay. A practical shows its table of readings and a box for each part: a word, a number with its unit beside it, or a written answer. Structured answers (diagram labels, matches, steps, parts) are saved as text, one entry each |
| **My results** (`/my-results`) | Released scores, newest first; open one for the question-by-question review once the exam has closed |

How sitting an exam behaves:

- **The server owns the clock.** The countdown starts from the server's `seconds_left` and is measured
  with the browser's monotonic clock, so a wrong computer clock or a sleeping tab doesn't change it. The
  server refuses late answers whatever the screen shows.
- **Answers save as they're chosen** (`useAnswerSaver`), one request at a time, the latest choice per
  question winning. **Typed answers save when typing pauses** (1.5 seconds), when the box is left, or
  before moving on or handing in, because every save is kept as an answer event: an essay typed key by
  key is one or a few saves, not one per letter. A failed save retries every three seconds; the bar says
  how many answers aren't saved yet, and the browser warns before leaving the page with unsaved answers.
  Handing in is refused while anything is unsaved, so nothing shown as given is lost.
- **Resuming**: reopening the attempt (a reload, another computer) shows the saved answers, opens at the
  first unanswered question, and the clock has kept running.
- **When time runs out** the page stops taking answers, lets the last saves through, and waits for the
  server to finish the attempt, so it's recorded as time running out rather than handed in. If the page
  is closed, the server finishes the attempt anyway the next time anything reads it.
- **Students never see answer keys.** The review shows their own answer (chosen or written) marked right,
  wrong or part marks, and their teacher's comment, never which option was correct, the accepted answers
  or the marking guide: the API doesn't send them.

Pages under `(school)` are client components that fetch from the API, so they stay compatible with
a static export for the offline desktop app later. Styling is plain CSS: design tokens and shared
classes in `src/app/globals.css`, and CSS modules beside each page or component. System fonts only,
so pages render on school networks without internet access.

## Coming next

The screens are being built in stages, each its own pull request:

1. **Foundation** (built): sign-in, the signed-in shell, dashboard and account.
2. **School setup** (built) for school admins: the school profile and logo, accounts (including exam
   coordinators and bulk import), sessions and terms, classes, departments, subjects and topics,
   enrolment and teaching assignments.
3. **Teaching**, in three parts:
   1. **Question bank** (built): questions and passages.
   2. **Exams** (built): the exam builder, submitting, approvals, publishing, and who has started.
   3. **Results** (built): releasing results, class results, item analysis and marked scripts.
4. **Students** (built): sitting exams (timer, autosave, resume) and their results. Built before the
   staff results screens, so an exam can be run end to end in the browser.
5. **Materials and AI drafts** (built): uploading and approving learning materials, asking for AI drafts
   and reviewing them into the question bank.
6. **More question types and marking** (built, ADR 0006): writing and sitting multiple-answer, short-answer,
   number and essay questions, marking written answers, and marks and comments in results.
7. **Lab computers** (built, ADR 0007): exam settings, lab computers (with the lab app's installer), exam
   codes, USB packages and results. The lab app itself is `apps/desktop`.
