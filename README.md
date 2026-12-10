# cis117-final
A Tkinter app that uses the Gemini API to teach vocabulary, quiz you on it, and save your results in SQLite.

Demo Video: (https://drive.google.com/file/d/1Ll4d9QUVVAWOajt5T4wvM-6IbSpkZns2/view?usp=drive_link)

The program has a setting RESET_ON_START.

When it is `True`, the database is erased every time the program starts, so each run begins with no saved results Results are still saved and can be reviewed with the "Saved Results" button during a single run.

To keep results between runs, change it to `RESET_ON_START = False`.