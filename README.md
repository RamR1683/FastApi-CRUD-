# User CRUD: FastAPI + jumonji + Vercel

## 1. Install
Python 3.13 or newer, Git, and Node.js (for the Vercel CLI).

## 2. Run locally
Open a terminal in this folder.

    python -m venv .venv
    .venv\Scripts\activate          # Windows
    source .venv/bin/activate       # Mac / Linux
    pip install -r requirements.txt
    uvicorn app:app --reload

Open http://127.0.0.1:8000 (UI) and http://127.0.0.1:8000/docs (backend API).

## 3. Test
- The page shows 50 users.
- Add, edit and delete a user.
- Add the same name and country twice: you get a "already exists" message.
- In /docs, try POST /api/users and refresh the UI.

## 4. Push to GitHub
Create an empty repository on github.com, then:

    git init
    git add .
    git commit -m "User CRUD"
    git branch -M main
    git remote add origin https://github.com/YOUR_NAME/user-crud.git
    git push -u origin main

## 5. Deploy
On vercel.com: Add New > Project > import the repository > Deploy.
Or from the terminal:

    npm i -g vercel
    vercel login
    vercel --prod

## 6. Keep data permanently (optional)
jumonji stores data in memory, so changes are lost on restart.
Create a free MongoDB Atlas cluster, add `pymongo` to requirements.txt,
set MONGODB_URI in Vercel (Settings > Environment Variables), and redeploy.

## API
| Method | URL | Action |
|---|---|---|
| GET | /api/teams | List teams |
| GET | /api/users, /api/users/{id} | Read |
| POST | /api/users | Create |
| PUT | /api/users/{id} | Update |
| DELETE | /api/users/{id} | Delete |