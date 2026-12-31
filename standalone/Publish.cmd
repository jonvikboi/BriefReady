@echo off
cd /d "%~dp0"
setlocal
set "dest=%TEMP%\BriefReady-%RANDOM%-%RANDOM%"
set "bundle=%CD%\BriefReady.bundle"
if not exist "%bundle%" (
  echo Use this helper in the original extracted ZIP with BriefReady.bundle.
  goto end
)
echo Publishing the bundled commits to jonvikboi/BriefReady on feature/briefready.
echo Any edits made after extraction are excluded.
echo Working copy at "%dest%"
git clone https://github.com/jonvikboi/BriefReady.git "%dest%" || goto end
cd /d "%dest%" || goto end
git show-ref --verify --quiet refs/remotes/origin/feature/briefready
if not errorlevel 1 (
  echo Remote branch already exists. Stopping.
  goto end
)
git fetch "%bundle%" refs/heads/feature/briefready:refs/heads/import-source || goto end
git rev-parse --verify HEAD >nul 2>&1
if errorlevel 1 (
  git switch -c feature/briefready import-source || goto end
) else (
  git switch -c feature/briefready || goto end
  git merge --allow-unrelated-histories --no-edit import-source || goto end
)
git push -u origin feature/briefready || goto end
echo Published feature/briefready successfully.
:end
pause
