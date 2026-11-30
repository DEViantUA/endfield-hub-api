# Збірка і публікація на PyPI

Назва дистрибутива — `endfield-hub-api`, назва імпорту — `endfield_hub_api`.
Готовий архів для випуску містить `dist/endfield_hub_api-0.3.2-py3-none-any.whl`
і `dist/endfield_hub_api-0.3.2.tar.gz`. Розпакуй ZIP; індекс отримує ці два
файли з `dist`.

## Щоб завантажити готові файли

У корені розпакованого ZIP виконай у PowerShell:

```powershell
py -m pip install twine
py .\upload_pypi.py
py .\upload_pypi.py --repository pypi
```

Перший виклик скрипта перевіряє файл контрольних сум і метадані дистрибутивів.
З `--repository pypi` він перевіряє їх і передає в PyPI через Twine. Коли Twine
запитає пароль, встав API-токен зі [сторінки налаштувань PyPI](https://pypi.org/manage/account/#api-tokens).
Для пробного випуску використай `--repository testpypi` і токен з
[TestPyPI](https://test.pypi.org/manage/account/#api-tokens). Це різні облікові
записи й токени. Для першої публікації нового пакета потрібен токен, що має
право створити проєкт на відповідному індексі; наступні випуски можна робити
токеном із доступом лише до цього проєкту.

Еквівалентні команди без скрипта:

```powershell
py -m twine check --strict .\dist\*
py -m twine upload --repository-url https://upload.pypi.org/legacy/ --username __token__ .\dist\*
```

На Linux/macOS заміни `py` на `python3`, а шляхи запиши як `dist/*`.
Номер `0.3.2` використовуй для першого завантаження цієї збірки; для нових
файлів після публікації підніми версію.

## Щоб зібрати з GitHub або вихідного архіву

```powershell
py -m pip install build twine
py -m build
py -m twine check --strict .\dist\*
```

Перед наступним випуском звір версію в `pyproject.toml` та
`src/endfield_hub_api/client.py`, онови `CHANGELOG.md` і збирай у порожню
`dist/`. У репозиторії виробничого сайту змінювати нічого не потрібно.
Офіційна довідка: [PyPA Packaging Guide](https://packaging.python.org/en/latest/tutorials/packaging-projects/)
і [Twine](https://twine.readthedocs.io/en/stable/).
