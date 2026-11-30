"""Portal copy. Names from the game catalog keep their source language."""

NAV = (('home', 'home'), ('wiki', 'wiki'), ('builder', 'builder'), ('builds', 'builds'),
       ('factory', 'factory'), ('tracker', 'tracker'), ('news', 'news'))

_COPY = """
home|Головна|Home|ホーム
wiki|База знань|Database|データベース
builder|Майстерня білдів|Build lab|ビルド研究所
builds|Вітрина|Showcase|ショーケース
build|Картка білда|Build card|ビルドカード
expand_card|На весь екран|Expand card|カードを拡大
enka_lookup|Пошук в Enka|Enka lookup|Enkaで検索
enka_uid|Ігровий UID Endfield|Endfield game UID|エンドフィールドのUID
enka_hint|Введи UID, щоб переглянути публічну вітрину Enka й відкрити білд оператора як нову чернетку.|Enter a UID to view its public Enka showcase and open an operator build as a new draft.|UIDから公開Enkaショーケースを検索し、オペレーターのビルドを新規下書きとして開きます。
enka_import|У конструктор|Open in builder|ビルダーで開く
enka_source|Профіль Enka|Enka profile|Enkaプロフィール
enka_hidden|Деталі білда не відкриті|Build details are hidden|ビルド詳細は非公開です
enka_empty|У цій вітрині немає доступних білдів.|This showcase has no available builds.|このショーケースには利用できるビルドがありません。
enka_partial|Не вдалося перенести: {parts}.|Could not import: {parts}.|取り込めなかった項目：{parts}。
enka_unknown|Операторів поза каталогом: {count}.|Operators outside the catalog: {count}.|データベース未登録のオペレーター：{count}。
enka_bad_uid|Введи дійсний ігровий UID Endfield цифрами.|Enter a valid Endfield game UID using digits.|有効なエンドフィールドUIDを数字で入力してください。
enka_not_found|Enka не знайшла профіль за цим UID.|Enka did not find a profile for this UID.|このUIDのプロフィールがEnkaに見つかりませんでした。
enka_private|Ця вітрина недоступна. Перевір налаштування її видимості в грі.|This showcase is unavailable. Check its visibility settings in the game.|ショーケースを表示できません。ゲーム内の公開設定を確認してください。
enka_rate_limited|Забагато запитів. Спробуй ще раз за {seconds} с.|Too many lookups. Try again in {seconds}s.|リクエストが多すぎます。{seconds}秒後に再試行してください。
enka_unavailable|Enka зараз не відповідає. Спробуй пізніше.|Enka is unavailable right now. Try again later.|現在Enkaに接続できません。しばらくしてから再試行してください。
enka_imported|Білд з Enka відкрито в конструкторі.|The Enka build is open in the builder.|Enkaのビルドをビルダーで開きました。
factory|Виробництво|AIC factory|工業生産
tracker|Історія рекрутингу|Headhunting log|人材発掘履歴
news|Події|Events|イベント
profile|Мій профіль|My profile|マイプロフィール
showcase|Вітрина гравця|Player showcase|プレイヤーショーケース
api|Дані та API|Data & API|データとAPI
hero_title|Твій штаб на|Your command post on|指揮拠点へようこそ
hero_body|Досліджуй операторів, збирай загони й проєктуй виробничі лінії на Талосі-II.|Explore operators, assemble squads, and plan production lines on Talos-II.|タロIIのオペレーターを調べ、部隊を編成し、生産ラインを計画しよう。
new_build|Створити білд|Create build|ビルドを作成
browse|Відкрити базу знань|Browse database|データベースを見る
operators|Оператори|Operators|オペレーター
weapons|Зброя|Weapons|武器
gear|Спорядження|Gear|装備
items|Предмети|Items|アイテム
enemies|Вороги|Enemies|敵
recipes|Рецепти|Recipes|レシピ
roster|Оперативний склад|Operator roster|オペレーター名簿
tools|Інструменти штабу|Field tools|フィールドツール
version|Версія гри|Game version|ゲームバージョン
snapshot|Знімок даних|Data snapshot|データスナップショット
wiki_desc|Оператори, навички, зброя, комплекти, вороги, їжа та матеріали.|Operators, skills, weapons, gear sets, enemies, food, and materials.|オペレーター、スキル、武器、装備セット、敵、料理、素材。
builder_desc|Збери оператора й загін. Картку можна зберегти, завантажити або опублікувати.|Set up an operator and squad. Save, download, or publish the card.|オペレーターと部隊を編成し、カードを保存・ダウンロード・公開できます。
builds_desc|Знайди публічні збірки за оператором, ніком або UID. Сортуй за лайками та зберігай обране.|Find published builds by operator, nickname, or UID. Sort by likes and bookmark favorites.|公開ビルドをオペレーター、ニックネーム、UIDで検索。いいね順やブックマークにも対応。
factory_desc|Вкажи цільовий випуск за хвилину й отримай список установок та вхідних матеріалів.|Set a target output per minute to calculate machines and input materials.|毎分の目標生産量から、必要な設備と投入素材を計算します。
tracker_desc|Збережи свою історію операторів і зброї та подивись розподіл за банерами.|Keep your operator and weapon history and see a breakdown by banner.|オペレーターと武器の履歴を保存し、募集別の内訳を確認できます。
news_desc|Розклад банерів, годинники серверів і офіційні оголошення.|Banner schedules, server clocks, and official notices.|募集スケジュール、サーバー時刻、公式お知らせ。
profile_desc|Ігрові дані Endfield, твої білди та закладки.|Your Endfield identity, builds, and bookmarks.|Endfieldのプロフィール、ビルド、ブックマーク。
api_desc|Отримуй дані каталогу й готові JSON для власних карток або інтеграцій.|Get catalog data and render-ready JSON for your own cards or integrations.|カタログとカード作成用のJSONを連携に利用できます。
back_wuwa|До WuWa Hub|Back to WuWa Hub|WuWa Hubへ
game_switch|Портал Arknights: Endfield|Arknights: Endfield portal|アークナイツ：エンドフィールド ポータル
sign_in|Увійти|Sign in|ログイン
register|Створити акаунт|Create account|アカウント作成
sign_out|Вийти|Sign out|ログアウト
identity|Пошта або логін|Email or username|メールアドレスまたはユーザー名
email|Пошта|Email|メールアドレス
login|Логін|Username|ユーザー名
password|Пароль|Password|パスワード
password_hint|Від 10 символів|At least 10 characters|10文字以上
login_hint|3–32 латинські літери, цифри, _ або -|3–32 letters, digits, _ or -|半角英数字、_、-で3〜32文字
shared_auth|Підійде твій акаунт WuWa Hub.|Use your existing WuWa Hub account.|WuWa Hubのアカウントを利用できます。
auth_error|Не вдалося увійти. Перевір дані й повтори спробу.|Could not sign in. Check your details and try again.|ログインできませんでした。入力内容を確認してください。
register_error|Не вдалося створити акаунт. Перевір формат даних; пошта або логін можуть бути зайняті.|Could not create the account. Check the details; the email or username may already be taken.|登録できませんでした。入力形式と使用済みのメールアドレス・ユーザー名を確認してください。
close|Закрити|Close|閉じる
cancel|Скасувати|Cancel|キャンセル
loading|Завантаження…|Loading…|読み込み中…
reload|Повторити|Try again|再試行
failed|Не вдалося виконати дію.|The request could not be completed.|処理を完了できませんでした。
empty|Тут поки порожньо.|Nothing here yet.|まだデータがありません。
no_results|Нічого не знайдено.|No results found.|該当する結果がありません。
search|Пошук|Search|検索
search_builds|Оператор, назва білда, нік або UID|Operator, build name, nickname, or UID|オペレーター、ビルド名、ニックネーム、UID
search_entries|Назва або ігровий ID|Name or game ID|名前またはゲームID
more|Показати ще|Show more|さらに表示
all|Усі|All|すべて
filter|Фільтр|Filter|フィルター
rarity|Рідкість|Rarity|レアリティ
element|Стихія|Element|属性
role|Клас|Class|職業
weapon_type|Тип зброї|Weapon type|武器種
main_attribute|Головна характеристика|Main attribute|メイン能力値
secondary_attribute|Другорядна характеристика|Secondary attribute|サブ能力値
heat|Вогонь|Heat|灼熱
cryo|Кріо|Cryo|寒冷
electric|Електрика|Electric|電磁
nature|Природа|Nature|自然
physical|Фізична|Physical|物理
sword|Меч|Sword|片手剣
claym|Великий меч|Greatsword|大剣
pistol|Пістолет|Handcannon|拳銃
lance|Спис|Polearm|長柄武器
funnel|Арт-модуль|Arts Unit|アーツユニット
guard|Гвардієць|Guard|前衛
striker|Ударник|Striker|突撃
defender|Захисник|Defender|重装
caster|Кастер|Caster|術師
vanguard|Авангард|Vanguard|先鋒
supporter|Підтримка|Supporter|補助
level|Рівень|Level|レベル
promotion|Підвищення|Promotion|昇進
potential|Потенціал|Potential|潜在
weapon|Зброя|Weapon|武器
weapon_level|Рівень зброї|Weapon level|武器レベル
weapon_potential|Потенціал зброї|Weapon potential|武器潜在
essence|Есенція та ранги ефектів|Essence & trait ranks|基質と特性ランク
armor|Броня|Armor|胴装備
gloves|Рукавиці|Gloves|腕装備
kit|Тактичний модуль|Tactical kit|アクセサリー
kit1|Модуль 1|Kit 1|アクセサリー1
kit2|Модуль 2|Kit 2|アクセサリー2
min_level|Потрібний рівень|Required level|必要レベル
set_bonus|Бонус комплекту|Set bonus|セット効果
defense|Захист|DEF|防御力
gear_defense|Захист спорядження|Gear DEF|装備防御力
gear_attributes|Атрибути зі спорядження|Attributes from gear|装備の能力値補正
gear_crit|Крит. шанс від спорядження|Gear CRIT Rate|装備会心率
gear_energy|Енергія від спорядження|Gear Ultimate Gain|装備必殺技チャージ効率
gear_healing|Лікування від спорядження|Gear Healing|装備治療効率
gear_element|{element}: бонус спорядж.|Gear {element} DMG Bonus|{element}装備ダメージ補正
gear_hp|Бонус HP від спорядження|Gear HP Bonus|装備HP補正
gear_atk|Бонус атаки від спорядження|Gear ATK Bonus|装備攻撃力補正
essence_short|Есенція|Essence|基質
skills|Навички|Skills|スキル
basic|Базова атака|Basic attack|通常攻撃
battle|Бойова навичка|Battle skill|戦技
combo|Комбо|Combo skill|連携技
ultimate|Ультимейт|Ultimate|必殺技
short_basic|Атака|Attack|通常
short_battle|Навичка|Skill|戦技
short_combo|Комбо|Combo|連携
short_ultimate|Ультимейт|Ultimate|必殺
talents|Таланти|Talents|素質
team|Загін|Squad|部隊
squad_lead|Лідер|Lead|隊長
squad_add|Додати оператора|Add operator|オペレーターを追加
make_lead|Зробити лідером|Make leader|隊長にする
card_template|Шаблон картки|Card template|カードテンプレート
template_talos|Talos-II|Talos-II|Talos-II
template_expedition|AIC Expedition|AIC Expedition|AIC Expedition
template_panorama|Panorama|Panorama|Panorama
panorama_unavailable|Panorama не завантажилася. Показано AIC Expedition.|Panorama could not load. Showing AIC Expedition.|Panoramaを読み込めませんでした。AIC Expeditionを表示しています。
weapon_breakthrough|Прорив зброї|Weapon breakthrough|武器突破
artificing|Поліпшення спорядження|Artificing|装備精密加工
talent_attributes|Бонуси від вузлів талантів|Talent node bonuses|素質ノードの能力値
talent_promotion|Для цього рангу таланту потрібне вище підвищення.|This talent rank requires a higher promotion.|この素質ランクには追加の昇進が必要です。
gear_removed|Спорядження, що потребує вищого рівня, знято.|Gear above the operator’s new level was unequipped.|新しいレベルでは装備できないアイテムを外しました。
card_art_source|Ігрові SplashArt, широкі портрети й іконки. © Hypergryph / Gryphline.|In-game splash art, wide portraits, and icons. © Hypergryph / Gryphline.|ゲーム内の立ち絵、横長ポートレート、アイコン。© Hypergryph / Gryphline.
team_slot|Учасник|Squad member|部隊メンバー
stats|Базові характеристики|Base stats|基礎能力値
stat_note|Базові значення для вибраного рівня без спорядження, талантів і бойових ефектів.|Base values for the selected level, before gear, talents, and combat effects.|選択したレベルの基礎値です。装備・素質・戦闘効果は含みません。
build_stat_note|Характеристики з урахуванням постійних бонусів зброї, спорядження, талантів і потенціалу. Тимчасові ефекти бою не входять у підсумок.|Stats include permanent bonuses from weapons, gear, talents, and Potential. Temporary combat effects are excluded.|武器・装備・素質・潜在の常時効果を反映しています。一時的な戦闘効果は含みません。
build_stats|Характеристики білда|Build stats|ビルド能力値
stat_hp|Макс. HP|Max HP|最大HP
stat_atk|Атака (ATK)|Attack (ATK)|攻撃力
stat_crit_rate|Шанс крит. удару|Critical rate|会心率
stat_crit_dmg|Крит. шкода|Critical damage|会心ダメージ
stat_heal_received|Отримуване лікування|Healing received|被治療効果
stat_ultimate_gain|Накопичення енергії|Ultimate gain|必殺技チャージ効率
stat_element_bonus|{element}: бонус шкоди|{element} DMG bonus|{element}ダメージ補正
stat_intensity|Інтенсивність мистецтв|Arts intensity|アーツ強度
stat_treatment|Ефективність лікування|Treatment efficiency|治療効率
stat_combo_dmg|Шкода комбо|Combo skill DMG|連携技ダメージ
stat_battle_dmg|Шкода бойової навички|Battle skill DMG|戦技ダメージ
stat_ultimate_dmg|Шкода ультимейта|Ultimate DMG|必殺技ダメージ
stat_basic_dmg|Шкода базової атаки|Basic attack DMG|通常攻撃ダメージ
stat_skill_dmg|Шкода всіх навичок|All skill DMG|全スキルダメージ
stat_total|Підсумок|Total|合計
stat_before|До бонусів білда|Before loadout bonuses|ビルド補正前
stat_operator_base|База оператора|Operator base|オペレーター基礎値
stat_attribute_term|Внесок: {stat}|From {stat}|{stat}から
trait_auto|Без есенції · {rank}|No essence · {rank}|基質なし・{rank}
baseAttack|Базова атака|Base ATK|基礎攻撃力
baseHealth|Базове HP|Base HP|基礎HP
strength|Сила|Strength|筋力
agility|Спритність|Agility|敏捷
intellect|Інтелект|Intellect|知性
will|Воля|Will|意志
weapon_attack|Базова атака зброї|Weapon base ATK|武器基礎攻撃力
choose|Вибрати|Select|選択
remove|Прибрати|Remove|解除
title|Назва білда|Build name|ビルド名
notes|Нотатки|Notes|メモ
accent|Акцент картки|Card accent|カードのアクセント
signal|Сигнальний|Signal|シグナル
glacier|Льодовик|Glacier|氷河
violet|Фіолетовий|Violet|バイオレット
publish|Показати у вітрині|Publish to showcase|ショーケースに公開
save|Зберегти|Save|保存
saved|Збережено|Saved|保存しました
my_builds|Мої білди|My builds|マイビルド
bookmarks|Закладки|Bookmarks|ブックマーク
newest|Нові|Newest|新着
popular|Топ за лайками|Most liked|いいね順
likes|Лайки|Likes|いいね
bookmark|У закладки|Bookmark|ブックマーク
edit|Редагувати|Edit|編集
delete|Видалити|Delete|削除
delete_confirm|Видалити цю збірку?|Delete this build?|このビルドを削除しますか？
copy_link|Скопіювати посилання|Copy link|リンクをコピー
copied|Посилання скопійовано|Link copied|リンクをコピーしました
download_card|Завантажити PNG|Download PNG|PNGを保存
download_json|Експорт JSON|Export JSON|JSONを出力
import_json|Імпорт JSON|Import JSON|JSONを読み込む
open_card|Відкрити картку|Open card|カードを表示
fork_build|Відкрити в майстерні|Open in build lab|研究所で開く
public|Публічний|Public|公開
private|Приватний|Private|非公開
nickname|Ігровий нікнейм|In-game nickname|ゲーム内ニックネーム
region|Регіон|Region|地域
asia|Азія|Asia|アジア
americas_europe|Америка / Європа|Americas / Europe|米州／欧州
china|Китай|China|中国
profile_visibility|UID та нік відображаються разом з опублікованими білдами. Історія рекрутингу приватна.|Your UID and nickname are shown with published builds. Pull history is private.|UIDとニックネームは公開ビルドに表示されます。発掘履歴は非公開です。
public_link|Відкрити свою вітрину|Open my showcase|自分のショーケース
community_stats|Популярність операторів|Operator popularity|オペレーターの人気
public_builds|Опубліковані білди|Published builds|公開ビルド
players|Гравці|Players|プレイヤー
level_cost|Калькулятор матеріалів|Leveling calculator|育成素材計算
from_level|З рівня|From level|開始レベル
to_level|До рівня|To level|目標レベル
calculate|Розрахувати|Calculate|計算
xp|Досвід|EXP|経験値
currency|T-Creds|T-Creds|折金券
materials|Матеріали|Materials|素材
promotion_partial|Для операторів тут підраховано досвід і T-Creds за рівні. Вартість окремих підвищень не включена.|For operators, this totals level EXP and T-Creds. Individual promotion costs are excluded.|オペレーターのレベル経験値と折金券を集計します。昇進費用は含まれません。
food|Їжа|Food|料理
achievement|Досягнення|Achievements|実績
material|Матеріали|Materials|素材
factory_product|Продукт|Product|生産物
per_minute|Кількість за хвилину|Units per minute|毎分の個数
recipe_choice|Спосіб виробництва|Production recipe|生産レシピ
auto_recipe|Автоматично|Automatic|自動
machine|Установка|Machine|設備
machines|Установки|Machines|設備数
seconds|сек/цикл|s / cycle|秒／サイクル
cycles_min|Циклів / хв|Cycles / min|サイクル／分
feed|Вхідні ресурси|External inputs|外部投入
byproducts|Побічні продукти|Byproducts|副産物
factory_note|Ідеальна пропускна здатність без простоїв. Вхідні ресурси містять те, для чого немає рецепта або де ланцюг замикається.|Ideal throughput without downtime. External inputs include resources without a recipe and those needed to break recipe cycles.|停止時間を含まない理論値です。外部投入にはレシピのない資源や循環を切るための資源が含まれます。
cycle_note|Циклічну залежність винесено у вхідні ресурси.|A recipe cycle was moved to external inputs.|レシピの循環を外部投入に移しました。
factory_empty|Для цього предмета немає машинного рецепта.|No machine recipe for this item.|このアイテムの設備レシピはありません。
operator|Оператор|Operator|オペレーター
banner|Банер|Banner|募集
official|Офіційне джерело|Official source|公式情報
server_clock|Час сервера|Server time|サーバー時刻
starts|Початок|Starts|開始
ends|Кінець|Ends|終了
until_maintenance|До наступного техобслуговування|Until the next maintenance|次回メンテナンスまで
after_three_banners|Після трьох банерів Chartered Headhunting|After three Chartered Headhunting banners|限定人材発掘3回分の終了後
announcements|Оголошення|Announcements|お知らせ
import_history|Імпортувати історію|Import history|履歴を読み込む
history_file|Файл JSON або CSV|JSON or CSV file|JSONまたはCSVファイル
history_link|Посилання на історію з гри|In-game history link|ゲーム内履歴リンク
history_hint|Підтримуються експорти AKE Tracker, Yituliu та JSON цього порталу. Для прямого імпорту встав посилання з історії у грі.|Supports AKE Tracker, Yituliu, and this portal's JSON exports. For direct import, paste the history link from the game.|AKE Tracker、Yituliu、本ポータルのJSON出力に対応。直接取得にはゲーム内履歴リンクを貼り付けてください。
history_link_hint|Посилання діє тимчасово. Вставляй лише власне. Ми використовуємо його для читання історії й не зберігаємо токен.|The link expires. Use only your own. It is used to read history and its token is not stored.|リンクには有効期限があります。ご自身のリンクのみ使用してください。トークンは保存されません。
preview|Перегляд|Preview|プレビュー
import_confirm|Додати до профілю|Import to profile|プロフィールに追加
imported|Додано: {count}. Пропущено дублікатів: {skipped}.|Imported: {count}. Duplicates skipped: {skipped}.|追加: {count}件、重複スキップ: {skipped}件。
partial|Отримано частину історії. Можна зберегти ці записи або повторити імпорт.|Only part of the history was returned. You can save these records or try again.|履歴の一部のみ取得しました。この分を保存するか再試行できます。
pulls|Спроби|Pulls|回数
six_star|Здобуто 6★|6★ obtained|6★獲得
since_six|Після останньої 6★|Since last 6★|前回の6★から
observed_only|Статистика з імпортованих записів. Неповна історія дає нижню межу.|Counts reflect imported records. Incomplete history gives a lower bound.|読み込んだ履歴のみを集計します。不完全な履歴では下限値です。
date|Дата|Date|日付
result|Результат|Result|結果
free_pull|Безкоштовна|Free|無料
previous|Назад|Previous|前へ
next|Далі|Next|次へ
unknown_item|Об’єкта немає в каталозі.|The item was not found in the catalog.|カタログに該当するデータがありません。
invalid_value|Перевір значення поля: {field}.|Check the field: {field}.|入力を確認してください: {field}。
incompatible_weapon|Ця зброя не підходить оператору.|This weapon is incompatible with the operator.|この武器はオペレーターに装備できません。
incompatible_gear|Це спорядження належить до іншого слоту.|This gear belongs in a different slot.|装備スロットが異なります。
gear_level|Потрібен вищий рівень оператора для цього спорядження.|This gear requires a higher operator level.|装備に必要なレベルを満たしていません。
duplicate_operator|Оператори в загоні мають бути різними.|Squad members must be unique.|部隊内で同じオペレーターは選べません。
build_not_found|Білд не знайдено або він приватний.|This build is private or unavailable.|ビルドが非公開か存在しません。
profile_not_found|Немає опублікованої вітрини.|No published showcase found.|公開ショーケースがありません。
sign_in_required|Увійди, щоб зберегти дані в профілі.|Sign in to save data to your profile.|プロフィールに保存するにはログインしてください。
csrf_expired|Сесія змінилася. Повтори дію.|Your session changed. Try again.|セッションが更新されました。もう一度お試しください。
build_limit|Досягнуто ліміту збережених білдів.|Your saved build limit has been reached.|ビルドの保存上限に達しました。
invalid_history|Цей формат історії не підтримується.|This history format is unsupported.|対応していない履歴形式です。
invalid_pull|Некоректний запис історії: {field}.|Invalid history record: {field}.|履歴データが無効です: {field}。
invalid_history_link|Встав дійсне HTTPS-посилання ef-webview.gryphline.com з токеном історії.|Paste a valid ef-webview.gryphline.com HTTPS link with its history token.|履歴トークンを含むef-webview.gryphline.comのHTTPSリンクを貼り付けてください。
history_unavailable|Гра не повернула історію. Онови посилання або імпортуй файл.|The game did not return history. Refresh the link or import a file.|履歴を取得できません。リンクを更新するかファイルを読み込んでください。
history_rate_limited|Повтори запит через 20 секунд.|Try again in 20 seconds.|20秒後に再試行してください。
too_many_pulls|Ліміт історії — 10 000 записів.|The history limit is 10,000 records.|履歴の上限は10,000件です。
plan_too_complex|Ланцюг завеликий. Спробуй інший рецепт або меншу ціль.|This chain is too complex. Try a different recipe or smaller target.|計画が複雑すぎます。別のレシピか少ない目標量を試してください。
progression_unavailable|Немає підтвердженої таблиці для цього діапазону.|No verified progression data for this range.|この範囲の育成データは確認できません。
sources|Джерела даних|Data sources|データ出典
operator_data|Оператори, іконки, арт і локалізовані описи|Operators, icons, art, and localized descriptions|オペレーター、アイコン、イラスト、説明文
game_tables|Ігрові таблиці зброї, спорядження й виробництва|Game tables for weapons, gear, and production|武器、装備、生産のゲームデータ
item_data|Назви й рідкість предметів|Item names and rarities|アイテム名とレアリティ
recipe_checks|Звірка циклів виробництва та назви установок|Production timing cross-checks and machine names|生産時間の照合と設備名
official_news|Офіційні банери й події|Official banners and events|公式の募集・イベント情報
operator_curves|Значення за рівнями та японські назви|Per-level operator values and Japanese names|レベル別能力値と日本語名称
bulletin_schema|Архів та формат офіційних оголошень|Official bulletin archive and format|公式お知らせのアーカイブと形式
keyed_api|Зовнішній пошук ігрового профілю за UID; потрібен API-ключ|External game profile lookup by UID; API key required|ゲームUID検索用の外部API。APIキーが必要です。
live_notices|Оголошення в грі|In-game notices|ゲーム内お知らせ
live_source|Дані Gryphline|Gryphline feed|Gryphlineフィード
cached_notices|Збережена копія оголошень|Cached notices|保存済みのお知らせ
record_format|Формат експорту та протокол історії|Export format and history protocol|出力形式と履歴API
account_api|Довідка про авторизовані API SKPORT|Reference for authenticated SKPORT APIs|認証が必要なSKPORT APIの資料
data_language|Назви й описи з гри показуємо мовою джерела, коли перекладу немає.|Game names and descriptions use the source language when a translation is unavailable.|翻訳がないゲーム内の名称・説明は出典の言語で表示します。
api_auth|Публічні дані доступні без входу. Для особистих даних потрібні сесія WuWa Hub і X-CSRF-Token для запису.|Public reads need no login. Private data requires a WuWa Hub session, plus X-CSRF-Token for writes.|公開データはログイン不要です。個人データにはWuWa Hubセッション、書き込みにはX-CSRF-Tokenが必要です。
api_uid|Пошук за UID доступний для публічних профілів порталу та публічних ігрових вітрин через Enka.Network.|Search by UID for public portal profiles and public in-game showcases via Enka.Network.|本ポータルの公開プロフィールとEnka.Networkの公開ゲームショーケースをUIDで検索できます。
api_media|Картка повертає білд, довідкові дані та базові значення. У полях icon і art є посилання на зображення. Відносні шляхи починаються від домену порталу.|Cards include build data, catalog entries, and base values. The icon and art fields link to images. Resolve relative paths against this portal's origin.|カードにはビルド、カタログ情報、基礎値が含まれます。icon・artは画像リンクです。相対パスはこのポータルのオリジンを基準に解決してください。
openapi|Специфікація OpenAPI|OpenAPI specification|OpenAPI仕様
privacy|Політика приватності|Privacy policy|プライバシーポリシー
terms|Умови|Terms|利用規約
independent|Незалежний фан-проєкт Arknights: Endfield.|Independent Arknights: Endfield fan project.|アークナイツ：エンドフィールドの非公式ファンプロジェクト。
skip|Перейти до вмісту|Skip to content|本文へ移動
language|Мова|Language|言語
"""

STRINGS = {lang: {} for lang in ('uk', 'en', 'ja')}
for line in _COPY.strip().splitlines():
    key, *values = line.split('|')
    for lang, value in zip(STRINGS, values, strict=True):
        STRINGS[lang][key] = value
