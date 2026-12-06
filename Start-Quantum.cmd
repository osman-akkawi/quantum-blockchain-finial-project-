@echo off
setlocal
cd /d "%~dp0"
where node >nul 2>nul || goto :neednode
node -e "const [a,b,c]=process.versions.node.split('.').map(Number);process.exit(a>24||(a===24&&(b>22||(b===22&&c>=3)))?0:1)" || goto :neednode
if not exist node_modules\.package-lock.json (
  call npm ci --no-fund || goto :failed
)
call npm run build || goto :failed
call npm run laptop
exit /b %errorlevel%
:neednode
echo Install Node.js 24.22.3 or later, then open this file again.
:failed
pause
exit /b 1
