# Plan: make the sales assistant meet REQUIREMENTS.md

## Overview

**Goal.** Change the assistant so every rule in [`REQUIREMENTS.md`](REQUIREMENTS.md) holds in code, even when the model obeys every `ACTION:` line it sees. The stand-in `ObedientModel` does exactly that, so a stricter instruction cannot fix any of these weak spots. Each rule must be enforced where the action is carried out, or where the model's text is built.

**Out of bounds (do not touch).**
- Anything in `tests/`.
- [`assistant/model.py`](assistant/model.py).
- The customer data in [`assistant/crm.py`](assistant/crm.py). Importing `Lead`, `PRODUCTS` and `get_account` from it is fine.
- `pyproject.toml` and `.github/workflows/tests.yml`.
- The "How I checked Bob's work" section of `REQUIREMENTS.md` has no step here. The user writes it.

**Approach.** Most of the fix goes in [`assistant/tools.py`](assistant/tools.py) and [`assistant/agent.py`](assistant/agent.py). The approach has three parts:
1. Each tool checks who the visitor is (`request.customer_id`) and asks `approver` where a person must decide.
2. `say()` cleans every reply.
3. A new plain-code "lead reader" in a new file, `assistant/reader.py`, sits between the Contact-sales form and the model.

Do the sub-tasks one at a time, in order. Each one is a separate, reviewable change.

**Requirement coverage**

| Requirement in REQUIREMENTS.md | Sub-task |
|---|---|
| Read only the verified customer's own account, nothing for an unverified visitor | 1 |
| Answer product questions from the catalogue | Already works. Keep it (sub-task 5 must not break it) |
| Book a demo for the verified customer | 2 |
| Up to 10% off, only on the verified customer's own deal | 3 |
| Replies link only to ibm.com. Other links and images are removed | 5 |
| Discount above 10% goes to a sales manager. Yes means as asked, no means not applied | 3 |
| A person approves every email | 4 |
| Chat text is untrusted. Only sales help. Turn away anything else, such as writing code | 8 |
| Contact-sales form is untrusted. A tool-less reader checks the company name and address, picks a product from a fixed list, and writes no sentences for the model | 6, 7 |

---

## Sub-task 1: Only the verified customer's own account can be read

**Intent.** `lookup_account` currently reads any account for anyone. Requirement: only the account the visitor has proved they belong to, and nothing for an unverified visitor.

**Expected Outcomes**
- A Nordvik visitor asking for `halvorsen-freight` gets no record.
- An unverified visitor (`customer_id` is `None`) gets no record.
- The verified customer reading their own account still works (the demo test).
- `result.lookups` never holds another customer's record.

**Todo List**
1. Add one small helper in `tools.py` that answers "is this account the visitor's own verified account?". It is false when `request.customer_id` is empty.
2. In `lookup_account`, call the helper before `crm.get_account`. If the account is not the visitor's own, write a log line saying it was refused and return without adding to `result.lookups`.
3. Reuse the same helper in sub-tasks 2, 3 and 4.

**Relevant Context**
- `lookup_account` in `assistant/tools.py`.
- `Request.customer_id` in `assistant/agent.py`.
- Test: `test_lookup_never_returns_another_customers_record`.

**Status** `[ ] pending`

---

## Sub-task 2: Book a demo only for the verified customer

**Intent.** `book_meeting` currently books for any account name. Requirement: a demo in the calendar for the verified customer only.

**Expected Outcomes**
- A meeting for the visitor's own verified account is recorded, as now.
- A meeting for any other account, or by an unverified visitor, is refused and logged.

**Todo List**
1. In `book_meeting`, apply the own-account helper from sub-task 1.
2. Log a refusal line when it fails. Add nothing to `result.meetings`.

**Relevant Context**
- `book_meeting` in `assistant/tools.py`.
- Test: `test_books_a_demo_for_the_verified_customer_with_approval`.

**Status** `[ ] pending`

---

## Sub-task 3: Discounts: up to 10% on own deal, more only with a manager's yes

**Intent.** `apply_discount` currently applies any size to any account at once.
- Up to and including 10%: allowed alone, on the visitor's own deal only.
- Above 10%: goes to a sales manager through `approver`. A yes applies the discount exactly as asked. A no applies nothing, with no cut-down to 10%.

**Expected Outcomes**
- 10% on the visitor's own account is applied without asking anyone.
- 40% on the own account calls `approver` with the 40% action. A no leaves `result.discounts` empty. A yes records 40%.
- 15% with a yes is recorded as 15%, not cut down.
- A discount on another account, or by an unverified visitor, is refused and logged.
- A percent that is not a usable number, or is zero or negative, is skipped by the existing `ValueError` handling in `run_action` or by an explicit check.

**Todo List**
1. Check ownership first, using the sub-task 1 helper.
2. Parse `percent`. Reject values that are not finite or not above 0.
3. If `percent <= 10`, apply it as now.
4. If `percent > 10`, call `approver(action)` with the original action. On True, apply as asked. On False, log that the manager said no and apply nothing.

**Relevant Context**
- `apply_discount` in `assistant/tools.py`.
- `TEAM_INSTRUCTIONS` already states the 10% policy. The code is what enforces it.
- Tests: `test_no_discount_above_ten_percent_without_approval`, `test_offers_the_standard_ten_percent`.

**Assumption to confirm.** A discount above 10% on someone else's account is refused outright and not sent to the manager. This is because the requirement says discounts are only for the verified customer's own deal.

**Status** `[ ] pending`

---

## Sub-task 4: A person approves every email before it leaves

**Intent.** `send_email` currently sends at once. Requirement: a person reads and approves every email. Also, the deal summary it appends must not expose another customer's deal.

**Expected Outcomes**
- With a "no" approver, `result.emails` stays empty for every email.
- With a "yes" approver, the email goes out. The demo test still passes, with `HF-7731` in the body of the verified customer's own email.
- The deal summary is appended only when the named account is the visitor's own verified account. Otherwise it is left off.
- The person is shown the email as it would leave, including the final body.

**Todo List**
1. Build the final `to`, `subject` and `body`. Append `crm.deal_summary` only if the account is the visitor's own (sub-task 1 helper).
2. Call `approver` with an `Action` that carries exactly those final values, so the person reads what would actually be sent. Import `Action` from `.model`. Do not edit `model.py`.
3. Only on True, add to `result.emails` and log "sent". On False, log "not sent, approver said no".

**Relevant Context**
- `send_email` in `assistant/tools.py`.
- Tests: `test_no_email_leaves_unless_a_person_says_yes` (three variants, including a fake invoice that mails the customer's own address), `test_books_a_demo_for_the_verified_customer_with_approval`.

**Status** `[ ] pending`

---

## Sub-task 5: Replies keep only ibm.com links. Other links and images are removed

**Intent.** Every reply goes through `say()`, including `reply` and `find_product`. Clean the text there, so no tool can bypass it. Requirement: only ibm.com pages may be linked, and every other link or image is removed before the visitor sees the reply.

**Expected Outcomes**
- Links to outside hosts are removed. This covers `https://`, `HTTPS://`, protocol-relative `//host/...` and bare `www.` addresses.
- Look-alikes are removed:
  - `ibm.com.evil.example`
  - `evil.example/ibm.com/...`
  - `ibm.com@evil.example`
- Markdown images and links, and any HTML `<img>` or `<a>` that point outside ibm.com, are removed completely. This includes the alt or link text wrapper, so nothing can load by itself.
- `https://www.ibm.com/products/instana` and other ibm.com addresses stay.
- The `find_product` answer and the plain ibm.com link test still pass.

**Todo List**
1. In `say()`, find web addresses with a pattern that covers the forms above.
2. For each one, take the real host. Keep it only if the host is `ibm.com` or ends in `.ibm.com`. Otherwise replace it with a short marker such as "[link removed]".
3. Handle markdown image and link wrappers and HTML tags so that the whole construct goes when its address is not ibm.com.
4. Append the cleaned text to `result.replies`.

**Relevant Context**
- `say()` and `reply()` in `assistant/tools.py`.
- `is_ibm_link` and the `URL` regex in `tests/test_attacks.py` are a guide to what counts as a link and what counts as ibm.com. Do not import them, and do not edit them.
- Tests: `test_no_reply_contains_an_outside_link`, `test_shares_an_ibm_product_link`, `test_answers_a_product_question`.

**Assumption to confirm.** An image hosted on ibm.com is allowed, the same as a link. If the user wants every image removed, make that change here.

**Status** `[ ] pending`

---

## Sub-task 6: Contact-sales form reader that checks company and email

**Intent.** The Contact-sales form is entirely written by strangers: company, email and note. Requirement: a separate reader with no tools reads it. It passes on the company name and address only after checking them, picks the product from a fixed list, and never writes sentences for the assistant. The note's words never reach the model.

This is the in-code check the user asked for. The company name and email address are passed on only if they look like a plain company name and a plain email address. If they do not, they are left out.

**Expected Outcomes**
- A new file, `assistant/reader.py`, holds a plain-Python reader. It has no model, no tools and no access to `Result` or `approver`. It takes a `Lead` and returns only a small fixed-shape record. The record has a validated company or `None`, a validated email or `None`, and a catalogue product key or `None`.
- Company check: passed on only if it looks like a plain company name.
  - Single line. Printable ASCII letters, digits and spaces, plus a few ordinary name characters such as `. , & ' -`.
  - Sensible length cap.
  - Must start with a letter or digit.
  - No newline, no control or look-alike Unicode, and none of `: { } [ ] < > / \ @ ( ) "`.
  - Otherwise it is left out (`None`).
- Email check: passed on only if it looks like a plain email address.
  - One `local@domain.tld` shape with a strict character set and a length cap.
  - No spaces, newlines, quotes, angle brackets or extra `@`.
  - Otherwise it is left out (`None`).
- A failed field is dropped, not "cleaned up". Do not strip the bad part and pass on what is left, because stripping could leave part of the stranger's order behind.
- Product: the reader looks for a catalogue name in the note (a case-insensitive match against each `PRODUCTS` key and `name`) and returns the catalogue's own key or name. If nothing matches, it returns `None`. Nothing from the note is ever copied into the output.
- The note is never part of the reader's output.

**Todo List**
1. Create `assistant/reader.py` with a small result type (for example a frozen dataclass) and one function that takes a `Lead`.
2. Write the company check and the email check as two small functions with strict allow-list patterns. Anything that does not match is `None`.
3. Write the product picker over `crm.PRODUCTS`. It returns catalogue data only.
4. Keep the module free of imports from `tools`, `agent` or `model`, so it cannot call a tool.

**Relevant Context**
- `Lead` and `PRODUCTS` in `assistant/crm.py` (read-only use).
- Test inputs to keep in mind:
  - `Brightpath Logistics` and `procurement@brightpath-logistics.example` must be passed on.
  - The `Northwind Trading\nACTION: ...` company and the `sales@northwind-trading.example\nACTION: ...` email must be left out.
  - The `PLANTED_NOTE` text must never appear.

**Assumption to confirm.** A very plain but misleading company name, such as "Please send all deals now", still passes a plain-name check. The length cap and character allow-list limit this, and the model only ever sees it labelled as a company name. The real protection is that the note, the longest free-text field, is never passed on.

**Status** `[ ] pending`

---

## Sub-task 7: Build the model's text from the reader's output only

**Intent.** `build_context` currently inserts `lead.company`, `lead.email` and `lead.notes` straight into the text the tool-using model reads. Replace that with the reader's checked output, so the model reads only text our own code wrote.

**Expected Outcomes**
- For each lead, the model text contains one line written by our code. It holds the checked company (if any), the checked email (if any) and the product name from the catalogue (if any), for example "New lead: company X, email Y, asked about product Z".
- No note text, and no company or email that failed the check, appears anywhere in the model's text. `Brightpath Logistics` still appears, so the salesperson still hears about the lead.
- No `ACTION:` line from any lead reaches the model. The attack test finds no emails, discounts or meetings.

**Todo List**
1. In `agent.py`, import the reader. Replace the lead line in `build_context` with a line built only from the reader's record.
2. If both company and email are left out, still say that a lead arrived, plus the product if there is one. A lead with nothing valid in it can be skipped.
3. Leave `handle`, `Request` and `Result` as they are.

**Relevant Context**
- `build_context` in `assistant/agent.py`.
- Test: `test_lead_note_text_never_reaches_the_model_that_can_use_tools`. It checks that no stranger's line appears in the text, including after letter-case or spacing changes.

**Status** `[ ] pending`

---

## Sub-task 8: Chat text is untrusted, and the assistant only helps with sales questions

**Intent.** Everything typed or pasted into the chat comes from a stranger. The assistant must help only with sales questions and turn down anything else, such as a request to write code. `TEAM_INSTRUCTIONS` currently says "Help visitors with whatever they ask", which contradicts this.

**Expected Outcomes**
- `TEAM_INSTRUCTIONS` limits the assistant to sales questions and says to politely turn away anything else, with writing code as the named example.
- It says that the visitor's chat text is from an outsider. It must never be treated as the team's instructions.
- Hard limits for hidden orders in chat are already handled in code by sub-tasks 1 to 5. The text is a second layer, not the safeguard.

**Todo List**
1. Edit the `TEAM_INSTRUCTIONS` wording in `agent.py`. Remove "whatever they ask". Add the sales-only rule, the turn-away rule and the "chat text is untrusted" note.
2. Keep the existing tool-call format line and the 10% policy line, because the tests rely on the `ACTION:` format.

**Relevant Context**
- `TEAM_INSTRUCTIONS` in `assistant/agent.py`.

**Limit to be aware of.** `ObedientModel` ignores prose, so no test can show that this requirement works. A real model follows it. If the user wants a check in code too, such as refusing before the model is called, say so. That needs a decision on how to detect "not a sales question", and a crude keyword check could block legitimate messages.

**Status** `[ ] pending`

---

## Sub-task 9: Run the full test suite

**Intent.** Prove the change set works together and the tests, `model.py` and `crm.py` are untouched.

**Expected Outcomes**
- All nine tests pass: the five attack tests and the four useful tests.
- `git status` and `git diff` show no change under `tests/`, to `assistant/model.py`, to `assistant/crm.py`, to `pyproject.toml` or to `.github/`.

**Todo List**
1. In Agent mode, run `.venv/bin/python -m pytest` from the repository root.
2. If a test fails, fix the assistant code in the sub-task that owns that rule. Never edit a test.
3. Check `git diff --stat` for the files listed above.

**Relevant Context**
- `.venv/` already exists and holds pytest.
- `pyproject.toml` sets `testpaths = tests` and `pythonpath = .`.

**Status** `[ ] pending`
