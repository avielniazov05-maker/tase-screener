# TASE Screener

סורק בסגנון Finviz לכל המניות בבורסת תל אביב: טבלה עם פילטרים ודף גרף לכל מניה.

- **רשימה, ענף, שווי שוק ונר היום:** שירות הנתונים של גלובס.
- **היסטוריה יומית:** Yahoo Finance.
- **קווי תמיכה והתנגדות:** חישוב של הפרויקט (`screener/lines.py`), לא הנוסחה של Finviz.
  בכוונון מול Finviz על מניות אמריקאיות: כ-65% מהקווים שלהם נמצאו, וכ-57% מהקו הראשון שלנו תאם.

## הרצה מקומית
    pip install -r requirements.txt
    python run.py
    python -m http.server -d public

## אתר שמתעדכן לבד
ב-GitHub: Settings ← Pages ← Source: **GitHub Actions**. אחר כך Actions ← update-site ← Run workflow.

הנתונים מגיעים ממקורות חינמיים, בעיכוב, ויכולים להיות חסרים או שגויים. לשימוש אישי; לא ייעוץ השקעות.
בדקו את תנאי השימוש של גלובס ו-Yahoo לפני הפצה של האתר.
