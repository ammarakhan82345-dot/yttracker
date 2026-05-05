# YT Tracker — Railway Deploy

## Yeh 4 files hain:
- app.py (backend)
- static/index.html (dashboard)
- requirements.txt
- Procfile

## Railway pe deploy kaise karein:

### Step 1: GitHub pe repo banao
1. github.com kholein (login karein)
2. Green "New" button dabayein
3. Repo name: `yttracker`
4. "Create repository" dabayein

### Step 2: Yeh files upload karein
1. Repo mein "uploading an existing file" link dabayein
2. `app.py`, `requirements.txt`, `Procfile` upload karein
3. `static` folder banao → `index.html` usme upload karein
4. "Commit changes" dabayein

### Step 3: Railway pe deploy karein
1. railway.app kholein → GitHub se login karein
2. "New Project" → "Deploy from GitHub repo"
3. `yttracker` repo select karein
4. Deploy shuru ho jayega (2-3 minute)

### Step 4: Environment Variables set karein
Railway dashboard mein → Variables tab:
```
BOT_TOKEN = 8799610969:AAHf6s2a3SytPuHBNKIXGpkY2EvPwHGzGj8
ADMIN_PASS = apna_password_yahan
```

### Step 5: Domain milega
Railway automatically URL deta hai jaise:
`https://yttracker-production.up.railway.app`

Isi URL pe jakar apna tracker use karein!

## Default password: admin123
(Railway pe ADMIN_PASS variable se change karein)
