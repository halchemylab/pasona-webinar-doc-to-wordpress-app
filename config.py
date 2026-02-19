from __future__ import annotations

from pathlib import Path

CONTACT_HTML = """<p>
Pasona N A, Inc.<br>
Email: <a href=\"mailto:infonews@pasona.com\" class=\"link-danger\">infonews@pasona.com</a>
</p>
<p>【注意事項】</p>
<ul>
<li>ウェビナーのご参加は、ご登録いただいたご本人様に限定します。ウェビナーご参加URLの第三者への転送は、厳禁とさせていただきます。</li>
<li>ウェビナーは、おひとり様1 台のデバイス（機器）でご参加ください。</li>
<li>ウェビナーの録画、録音などは禁止します。</li>
<li>安定したインターネット環境下でご参加ください。</li>
<li>ウェビナーは主催者側にて録画を行い、販促目的にて使用させていただく予定です。これは配信内容の記録を対象にしており、受信環境側の記録ではございません。</li>
</ul>
<p>【免責事項】</p>
<ul>
<li>ウェビナーは、Zoom ウェビナーを利用してインターネットで配信するため、ご利用のデバイス、インターネット環境などにより、ご参加いただけない場合がありますが、主催者側はその責任を負いかねます。</li>
<li>ウェビナーは、主催者の都合により中止、延期、または中断する場合があります。</li>
<li>ウェビナーの動画や音声など、すべての知的所有権は主催者側に帰属します。</li>
</ul>
"""

DEFAULT_LOCATION_ONLINE = "オンラインウェビナー（ツール：ZOOM）"
DEFAULT_FEE = "無料"
DEFAULT_LANGUAGE = "日本語"
DEFAULT_MODEL = "gpt-4o-mini"
MODEL_OPTIONS = ["gpt-4o-mini", "gpt-4.1-mini", "gpt-4.1"]

KPI_PATH = Path("data") / "kpi.json"

CANONICAL_SCHEMA = {
    "wp_title": "",
    "webinar_description": "",
    "three_points": "<ol><li></li><li></li><li></li></ol>",
    "speakers": [
        {
            "speaker_en_name": "",
            "speaker_jp_name": "",
            "speaker_title": "",
            "speaker_company": "",
            "speaker_bio": "",
        }
    ],
    "seminar_title": "",
    "date_time": "",
    "target_audience": "<ul><li></li></ul>",
    "location": "",
    "fee": DEFAULT_FEE,
    "language": DEFAULT_LANGUAGE,
    "contact_html": CONTACT_HTML,
}

EXPORT_FIELD_ORDER = [
    "wp_title",
    "webinar_description",
    "three_points",
    "speaker_1",
    "speaker_en_name",
    "speaker_jp_name",
    "speaker_title",
    "speaker_company",
    "speaker_bio",
    "seminar_title",
    "date_time",
    "target_audience",
    "location",
    "fee",
    "language",
    "contact_html",
]
