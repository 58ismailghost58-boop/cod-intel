COD INTEL DESKTOP — WINDOWS BUILD PACKAGE
==========================================

WHAT THIS IS
A Windows desktop news reader for Call of Duty and Activision coverage.
It checks RSS/search feeds at launch and every 15 minutes while the app is open,
stores articles in a local SQLite database, avoids duplicates, and supports search
and category filtering. Double-click a row to open its original article.

NEWS CLASSIFICATIONS
- Official: publisher/company or publisher-domain search results.
- Gaming News: broader gaming coverage.
- Community / Unverified: community-related coverage; not treated as confirmed fact.

BUILD A WINDOWS EXE WITHOUT INSTALLING PYTHON ON YOUR PC (CLOUD BUILD)
1. Create or sign in to a GitHub account.
2. Create a new empty repository, e.g. cod-intel.
3. Upload all files and folders from this package, including the hidden
   .github/workflows/build-windows.yml file.
4. Open the repository's Actions tab.
5. Select "Build COD Intel for Windows" and click "Run workflow".
6. When the workflow completes, open that run and download the
   CODIntel-Windows-x64 artifact.
7. Extract it. You will find CODIntel.exe. Double-click to run.

GitHub's Windows runner performs the EXE build. Python is not needed on your PC
for this cloud-build method. GitHub account and internet access are required.

BUILD LOCALLY (OPTIONAL)
If Python 3.10+ is already installed on a Windows PC, double-click
build_windows_exe.bat. The finished file will be dist\CODIntel.exe.
To run from source instead, double-click run_cod_intel.bat.

DATA & UPDATES
- The app stores its database under %LOCALAPPDATA%\CODIntel\codintel.db.
- Automatic refresh only happens while the app is running and the PC is online.
- The app does not fetch while closed or while the PC is off.
- Feeds/search services can be delayed, unavailable, or incomplete.
- Community items are not verified facts; open original sources and seek
  independent confirmation.
- This app stores headlines and feed summaries, not full article text.

INDEPENDENT PROJECT
COD Intel is an independent fan project and is not affiliated with or endorsed
by Activision or Call of Duty. Product and company names belong to their owners.
