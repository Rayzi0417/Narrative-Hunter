Set WshShell = CreateObject("WScript.Shell")
WshShell.CurrentDirectory = "D:\Narrative_Hunter"
WshShell.Run "cmd /c ""chcp 65001 >nul & cd /d D:\Narrative_Hunter & start http://localhost:8501 & streamlit run src/streamlit_app.py --server.port 8501""", 0, False
