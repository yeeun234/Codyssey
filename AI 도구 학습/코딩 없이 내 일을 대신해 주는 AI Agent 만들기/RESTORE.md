# Daily n8n Credential & Workflow Restore Guide

Use this checklist whenever you sit down at a freshly wiped Mac to restore your `n8n-kbeauty` container, Codyssey API key, Google Drive OAuth connection, and workflow.

---

## Part 1: Before Leaving (Save Backup)

Run these commands in Terminal before logging out for the day:

```bash
# 1. Export encrypted credentials and workflows inside the container
docker exec n8n-kbeauty n8n export:credentials --backup --output=/home/node/.n8n/backup/
docker exec n8n-kbeauty n8n export:workflow --backup --output=/home/node/.n8n/backup/

# 2. Copy the backup folder and encryption key (config) to your Desktop
mkdir -p ~/Desktop/n8n-backup
docker cp n8n-kbeauty:/home/node/.n8n/backup ~/Desktop/n8n-backup/
docker cp n8n-kbeauty:/home/node/.n8n/config ~/Desktop/n8n-backup/config
```

**Final step:** Upload the `~/Desktop/n8n-backup` folder to a **private folder in your Google Drive** (do not push it to GitHub).

---

## Part 2: Next Morning on a Wiped Mac (Restore)

### Step 1: Prepare Files
1. Open **Docker Desktop** and wait until the engine shows **Running**.
2. Clone your GitHub repository (which contains `docker-compose.yml`) onto your Mac.
3. Download your `n8n-backup` folder from Google Drive and place it on your **Desktop** (`~/Desktop/n8n-backup`).

### Step 2: Start the Container
Open **Terminal**, `cd` into your `n8n-kbeauty` project folder, and start n8n:

```bash
cd ~/코딩\ 없이\ 내\ 일을\ 대신해\ 주는\ AI\ Agent\ 만들기/n8n-kbeauty
docker compose up -d
```
*(If you cloned the repo to a different path, e.g., `~/Desktop/n8n-kbeauty`, adjust the `cd` path to match where `docker-compose.yml` is located.)*

### Step 3: Inject Encryption Key & Import Credentials/Workflows
Run these commands in Terminal to restore everything into the fresh container:

```bash
# 1. Copy the encryption key and backup files into the container
docker cp ~/Desktop/n8n-backup/config n8n-kbeauty:/home/node/.n8n/config
docker cp ~/Desktop/n8n-backup/backup n8n-kbeauty:/home/node/.n8n/backup

# 2. Import credentials and workflows
docker exec n8n-kbeauty n8n import:credentials --separate --input=/home/node/.n8n/backup/
docker exec n8n-kbeauty n8n import:workflow --separate --input=/home/node/.n8n/backup/

# 3. Restart n8n so the restored encryption key takes effect
docker restart n8n-kbeauty
```

### Step 4: Verify
1. Open **`http://localhost:5678`** in Chrome.
2. Check **Credentials** to confirm both your **Codyssey (OpenAI)** and **Google Drive** accounts are connected.
3. Open your workflow and run a test `.srt` file.