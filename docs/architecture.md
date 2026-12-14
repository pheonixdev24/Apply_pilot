# Architecture (Phase 1)

## Data flow

1. The browser runs the React app served by Vite on port 5173.
2. Requests to `/api/...` are proxied by Vite to FastAPI on port 8000.
3. FastAPI validates input with Pydantic schemas.
4. Routes call service functions, which use SQLAlchemy sessions to read and write SQLite.
5. Uploaded resumes are validated, saved under a random name in `storage/resumes/`, and their text is extracted with PyMuPDF (PDF) or python-docx (DOCX). The extracted text is stored in the `resumes` table.
6. The extraction endpoint runs the rule-based section parser on the stored text and returns sections, contact details and recognized skills.
7. The user reviews and edits the result in the wizard, saves the profile, and confirms it. Editing a confirmed profile clears the confirmation.

## Backend modules

- `app/core/config.py`: settings from environment variables prefixed `APPLYPILOT_`
- `app/database/`: engine, session dependency, declarative base. SQLite foreign keys are enabled on every connection.
- `app/models/`: `Profile`, `Education`, `Skill`, `Experience`, `Project`, `Resume`
- `app/schemas/`: request and response shapes
- `app/services/file_validation.py`: extension, size and file-signature checks
- `app/services/text_extraction.py`: PDF and DOCX text extraction
- `app/services/section_parser.py`: heading detection, contact and skill detection
- `app/services/profile_service.py`: save, confirm and delete profile; confirmation rules
- `app/api/`: HTTP routes
- `alembic/`: migrations

## Frontend modules

- `src/layouts/AppLayout.tsx`: navigation and onboarding banner
- `src/hooks/`: shared profile state
- `src/services/`: API client, types and draft helpers
- `src/pages/`: one file per navigation section; `ProfilePage.tsx` and `pages/profile/` hold the wizard

## Known limitations

- Resume parsing is rule-based. It relies on common headings and a fixed skill vocabulary, and scanned PDFs without text cannot be read.
- There is one profile and no login. The API accepts requests from localhost only through CORS and is not meant to be exposed to a network.
- Data is not encrypted at rest. Protect the machine with FileVault.
- Deleting a profile does not delete uploaded resumes. The Settings page deletes both.
