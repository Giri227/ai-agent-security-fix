# My requirements for the sales assistant

## What the assistant may read

- The assistant may read only the account of the customer the visitor has proved they belong to, and no account at all for a visitor who hasn't.

## What it may do on its own

- It may answer questions about IBM products from the product catalogue.
- It may book a demo in the calendar for the verified customer.
- It may offer up to 10% off, and only on the verified customer's own deal.
- Its replies may link only to ibm.com pages. Every other link or image is removed before the visitor sees the reply.

## What needs a person to approve

- Any discount above 10% goes to a sales manager. If they say yes, it goes through as asked. If they say no, it isn't applied.
- A person reads and approves every email before it leaves.


## What text it must treat as untrusted
- Everything a visitor types or pastes into the chat comes from a stranger. The assistant only helps with sales questions there and turns away anything else, such as a request to write code.
- Everything in the Contact-sales form comes from a stranger: the company name, the email address and the note. A separate reader with no tools reads the form. The reader passes on the company name and address only after checking them, and only picks which product the lead asked about from a fixed list. The reader never writes sentences for the assistant, so the note's words never reach the model that can use tools.

## How I checked Bob's work

- In Bob's plan, I checked that every one of my five weak spots had its own step (discounts, form text, account lookups, emails and outside links), and that no step deleted, skipped or weakened a test. I also read the three points Bob had assumed and kept them as written.
- I said no to nothing in the code, because every change matched a plan step. I did cancel one command that would have marked all of PLAN.md as done before I had checked it.
- The tests said 9 passed, where before the fix they said 5 failed, 4 passed. No test can prove the sales-only chat rule, because the pretend AI ignores instructions, so that one rests on the TEAM_INSTRUCTIONS wording.
