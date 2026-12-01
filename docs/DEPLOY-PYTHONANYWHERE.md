# Deploying Gig263 on PythonAnywhere (free)

This puts the site live at `https://USERNAME.pythonanywhere.com` for $0. Replace **USERNAME** everywhere with your PythonAnywhere username.

Almost every command below runs in a **PythonAnywhere Bash console** (a Linux terminal in your browser), not on your PC. You don't need PowerShell for the deploy itself.

> **Check before you start: which database will you get?** In January 2026 PythonAnywhere moved MySQL to its paid plans for *new* free accounts.
> - **Free account created before 15 January 2026:** MySQL is still included. Use **Option A**.
> - **New free account (signed up now):** No MySQL. Use **Option B, SQLite**. That's fine for launch traffic, and the code supports both.
>
> **Trai: you're signing up new, so follow Option B.**
>
> Free web apps also **switch off after one month unless you extend them**. See [Keeping it running](#keeping-it-running).

---

## 1. Create the account

1. Sign up at https://www.pythonanywhere.com/ (free "Beginner" plan). No card is needed.
2. Confirm your email address.

## 2. Get the code

Open **Consoles → Bash** and run:

```bash
git clone https://github.com/TinoTheo/gig263.git ~/gig263
python3.13 -m venv ~/.virtualenvs/gig263
~/.virtualenvs/gig263/bin/python -m pip install --upgrade pip
```

Then install the requirements. Pick **one** line:

```bash
~/.virtualenvs/gig263/bin/python -m pip install -r ~/gig263/requirements-mysql.txt   # Option A: MySQL
```

```bash
~/.virtualenvs/gig263/bin/python -m pip install -r ~/gig263/requirements.txt         # Option B: SQLite
```

If `python3.13` isn't found, run `ls /usr/bin/python3.*`, use the newest version listed (3.11 or later), and pick the same version in step 5.

## 3. Set up the database

### Option A: MySQL (older free accounts only)

1. Open the **Databases** tab. Set a MySQL password. Use letters and numbers only, so it works in the URL below without escaping.
2. Under "Create a database", enter `gig263`. PythonAnywhere names it `USERNAME$gig263`.
3. Click the database name to open a MySQL console, and make sure it stores emoji and all accents:

   ```sql
   ALTER DATABASE `USERNAME$gig263` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```

4. Note the host shown on the Databases tab. It's usually `USERNAME.mysql.pythonanywhere-services.com`.

You'll use this in the next step:

```
DATABASE_URL=mysql://USERNAME:YOUR_MYSQL_PASSWORD@USERNAME.mysql.pythonanywhere-services.com/USERNAME$gig263
```

### Option B: SQLite (new free accounts)

Nothing to set up. Leave `DATABASE_URL` out of `.env`, and the site uses `~/gig263/db.sqlite3`. The settings make simultaneous submissions wait their turn for up to 20 seconds instead of failing with "database is locked". See [Backups](#backups): that one file *is* your database.

## 4. Create the settings file

In the Bash console, generate a secret key and copy the output:

```bash
~/.virtualenvs/gig263/bin/python -c "import secrets; print(secrets.token_urlsafe(50))"
```

Create the settings file:

```bash
nano ~/gig263/.env
```

Paste this in, fill in the values, then save with **Ctrl+O, Enter** and exit with **Ctrl+X**:

```
DEBUG=false
SECRET_KEY=PASTE_THE_KEY_HERE
SITE_NAME=Gig263
ALLOWED_HOSTS=USERNAME.pythonanywhere.com
CSRF_TRUSTED_ORIGINS=https://USERNAME.pythonanywhere.com
# PythonAnywhere's "Force HTTPS" switch does the redirect (step 6).
SECURE_SSL_REDIRECT=false
# Option A only. Delete this line for SQLite:
DATABASE_URL=mysql://USERNAME:YOUR_MYSQL_PASSWORD@USERNAME.mysql.pythonanywhere-services.com/USERNAME$gig263
```

Never commit `.env`. It's already in `.gitignore`.

Now build the database tables, load the real cities and categories, and create your admin login:

```bash
cd ~/gig263
~/.virtualenvs/gig263/bin/python manage.py migrate
~/.virtualenvs/gig263/bin/python manage.py seed_events --no-samples
~/.virtualenvs/gig263/bin/python manage.py createsuperuser
~/.virtualenvs/gig263/bin/python manage.py collectstatic --noinput
```

`--no-samples` creates the 4 cities and 7 categories only. **Don't** run plain `seed_events` on the live site: it adds 20 fake events.

## 5. Create the web app

1. Open the **Web** tab → **Add a new web app** → **Next**.
2. Choose **Manual configuration**, *not* the "Django" option, which would make a new empty project. Pick the **same Python version** you used in step 2.
3. On the web app's page, fill in:

   | Setting | Value |
   |---|---|
   | Source code | `/home/USERNAME/gig263` |
   | Working directory | `/home/USERNAME/gig263` |
   | Virtualenv | `/home/USERNAME/.virtualenvs/gig263` |

4. Click the **WSGI configuration file** link. Delete everything in it, paste in the contents of [`deploy/pythonanywhere_wsgi.py`](../deploy/pythonanywhere_wsgi.py), change `USERNAME`, and save.
5. Under **Static files**, add two entries:

   | URL | Directory |
   |---|---|
   | `/static/` | `/home/USERNAME/gig263/staticfiles` |
   | `/media/` | `/home/USERNAME/gig263/media` |

   The second one serves uploaded posters.

## 6. Turn on HTTPS and go live

1. In the **Security** section of the Web tab, switch **Force HTTPS** on.
2. Press the green **Reload** button at the top.
3. Open `https://USERNAME.pythonanywhere.com/`. You should see the feed with "Nothing listed" until events are approved.
4. Open `https://USERNAME.pythonanywhere.com/admin/` and sign in with the superuser from step 4.

### Smoke test (about 5 minutes)

- [ ] On your phone, tap **+** in the tab bar, submit a test event with a poster, and time how long it takes.
- [ ] In `/admin/`, the event shows as **Pending (1)**. Approve it.
- [ ] It appears on the feed under the right time tab, city and category.
- [ ] Open the event, tap **Share on WhatsApp**, and send it to yourself. The preview shows the poster, title and date.
  WhatsApp caches previews, so if you change the poster, test with a new event.
- [ ] Delete the test event in the admin.

If something breaks, the **error log** link on the Web tab shows the Python error.

---

## Updating the site

After changes are pushed to GitHub, open a Bash console and run:

```bash
bash ~/gig263/deploy/update.sh
```

It pulls the code, installs requirements, migrates, collects static files, checks settings and reloads the site. If its last step can't find the WSGI file, press **Reload** on the Web tab.

## Keeping it running

- **Monthly extension:** free web apps switch off after a month unless extended. Log in at least once a month, open the **Web** tab and press the button to run it for another month (it shows the expiry date). Set a phone reminder. If it does switch off, files and data are kept, and extending it brings it back.
- **Disk space:** the free plan has 512 MB. Check it on the **Files** tab. Posters are shrunk on upload to at most 1600px (about 200–400 KB each, plus two small copies), so a few hundred events fit comfortably.
- **CPU:** the free plan has a small daily CPU allowance for consoles. Running `update.sh` is well within it.
- **Support:** PythonAnywhere no longer gives direct support to free accounts. Their forums and help pages are the place to look.

## Backups

Do this weekly during the festive season, and before any update.

**SQLite (Option B):** in a Bash console:

```bash
cd ~/gig263 && ~/.virtualenvs/gig263/bin/python manage.py dumpdata --natural-foreign --exclude contenttypes --exclude auth.permission --exclude sessions -o ~/backup-$(date +%F).json
```

Then download the file from the **Files** tab. You can also download `db.sqlite3` itself, but not while someone may be submitting an event.

**MySQL (Option A):** the same `dumpdata` command works.

**Posters:** download the `~/gig263/media` folder from the Files tab now and then.

To restore a backup onto a fresh database: `migrate`, then `loaddata backup-DATE.json`.

## Later: moving off the free plan

Everything comes from `.env`, so moving is mostly a settings change:

- **PythonAnywhere Developer plan:** about $10/month. It includes MySQL and a custom domain. Switch `DATABASE_URL` to MySQL and move the data with `dumpdata` / `loaddata`.
- **Any host with Postgres:** install `requirements-postgres.txt` and set `DATABASE_URL=postgres://…`.

When the site has its own domain, add it to `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`, and consider turning on HSTS.
