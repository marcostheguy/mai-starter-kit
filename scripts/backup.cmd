@echo off
rem Runs the backup from the kit folder, so Task Scheduler (which starts in System32) finds config.toml.
cd /d "%~dp0.."
py -3 scripts\backup.py %*
