
from __future__ import annotations

from .base import (
    AIProvider,
    Chapter,
    EssayContent,
    EssayRequest,
    PresentationContent,
    Reference,
    Slide,
    SlideRequest,
)


DEMO_NOTICE = {
    "uz": (
        "DEMO REJIM: bu hujjat namunaviy material asosida yaratilgan. "
        "Ilmiy faktlar va manbalar mustaqil tekshirilishi kerak."
    ),
    "ru": (
        "ДЕМО-РЕЖИМ: документ создан на основе демонстрационного материала. "
        "Научные факты и источники необходимо проверить."
    ),
}


# Har bir bob uchun alohida mazmuniy yo'nalishlar.
# Bu matnlar demo rejimiga tegishli, tekshirilgan ilmiy ma'lumot emas.
_CONTENT = {
    "uz": {
        "aspects": [
            "Nazariy asoslar va asosiy tushunchalar",
            "Tuzilishi va ishlash prinsiplari",
            "Amaliy qo'llanilishi va tahlili",
            "Afzalliklari va mavjud muammolar",
            "Rivojlanish tendensiyalari",
            "Takomillashtirish yo'nalishlari",
        ],
        "subtitles": [
            "Asosiy tushunchalar va ta'riflar",
            "Xususiyatlari va tahliliy jihatlari",
        ],
        "paragraphs": [
            [
                (
                    "{topic} tushunchasini o'rganishda, avvalo, "
                    "uning {subject} fanidagi o'rni va mazmunini aniqlash "
                    "muhim hisoblanadi. Mazkur yo'nalish tegishli nazariy "
                    "bilimlarni tizimli o'zlashtirishga xizmat qiladi."
                ),
                (
                    "Mavzuning nazariy asoslarini o'rganish jarayonida "
                    "asosiy atamalar, ularning o'zaro bog'liqligi va "
                    "qo'llanish doirasiga e'tibor qaratiladi. Ushbu "
                    "yondashuv keyingi tahlillar uchun boshlang'ich "
                    "nazariy poydevor yaratadi."
                ),
            ],
            [
                (
                    "{topic} bilan bog'liq tizim yoki jarayonni "
                    "tushunish uchun uning tarkibiy qismlarini alohida "
                    "ko'rib chiqish zarur. Har bir qismning vazifasi "
                    "umumiy natijaga ta'sir ko'rsatishi mumkin."
                ),
                (
                    "Ishlash prinsiplarini o'rganishda kirish ma'lumotlari, "
                    "bajariladigan jarayonlar va olinadigan natijalar "
                    "o'rtasidagi munosabat tahlil qilinadi. Bunday tahlil "
                    "tizimning umumiy ishlash mantig'ini tushunishga yordam beradi."
                ),
            ],
            [
                (
                    "{topic} mavzusining amaliy ahamiyati uning real "
                    "vazifalarni hal etishda qo'llanish imkoniyatlari "
                    "bilan belgilanadi. Amaliy yondashuv nazariy bilimlarni "
                    "muayyan sharoitlarda qo'llashni ko'zda tutadi."
                ),
                (
                    "Amaliy tahlil davomida qo'yilgan vazifa, mavjud "
                    "shart-sharoitlar va kutilayotgan natijalar o'zaro "
                    "taqqoslanadi. Natijada mavzuning foydali jihatlari "
                    "hamda qo'shimcha o'rganishni talab qiladigan tomonlari "
                    "aniqlanishi mumkin."
                ),
            ],
            [
                (
                    "Har qanday texnologiya yoki ilmiy yo'nalishning "
                    "ijobiy jihatlari bilan bir qatorda ayrim cheklovlari "
                    "ham mavjud bo'lishi mumkin. Ularni aniqlash "
                    "{topic} mavzusini xolis baholash imkonini beradi."
                ),
                (
                    "Muammolarni tahlil qilishda ularning kelib chiqish "
                    "sabablari, ta'sir doirasi va mumkin bo'lgan yechimlari "
                    "ko'rib chiqiladi. Taklif etiladigan yechimlar "
                    "amaliy sharoit va mavjud resurslarga mos bo'lishi lozim."
                ),
            ],
            [
                (
                    "{topic} yo'nalishining rivojlanishi yangi ilmiy "
                    "yondashuvlar, texnologik imkoniyatlar va amaliy "
                    "ehtiyojlar bilan bog'liq. Ushbu omillar sohaning "
                    "kelgusidagi rivojlanishiga ta'sir ko'rsatadi."
                ),
                (
                    "Rivojlanish tendensiyalarini o'rganish kelajakda "
                    "qanday vazifalar dolzarb bo'lishi mumkinligini "
                    "baholashga yordam beradi. Bunda mavjud tajriba "
                    "va yangi yondashuvlarni solishtirish muhimdir."
                ),
            ],
            [
                (
                    "{topic} bo'yicha takomillashtirish ishlari "
                    "mavjud holatni baholashdan boshlanadi. Aniqlangan "
                    "kamchiliklar asosida ustuvor vazifalar va "
                    "rivojlantirish yo'nalishlari belgilanadi."
                ),
                (
                    "Takomillashtirish bo'yicha takliflar samaradorlik, "
                    "ishonchlilik, qulaylik va iqtisodiy jihatlarni "
                    "hisobga olgan holda baholanishi mumkin. Yakuniy "
                    "yechim tanlangan vazifa va uning shartlariga bog'liq."
                ),
            ],
        ],
        "intro": [
            (
                "{topic} mavzusi {subject} fanining o'rganilishi "
                "lozim bo'lgan yo'nalishlaridan biridir. Ushbu mavzuni "
                "o'rganish tegishli tushunchalar, jarayonlar va ularning "
                "amaliy ahamiyatini anglashga yordam beradi."
            ),
            (
                "Mavzuning dolzarbligi uning nazariy bilimlar va "
                "amaliy vazifalar bilan bog'liqligida namoyon bo'ladi. "
                "Mazkur mustaqil ishda mavzuning asosiy jihatlari "
                "izchil tartibda ko'rib chiqiladi."
            ),
            (
                "Ishning maqsadi — {topic} mavzusiga oid asosiy "
                "tushunchalarni o'rganish, ularning xususiyatlarini "
                "tahlil qilish va umumiy xulosalarni shakllantirish."
            ),
            (
                "Ushbu maqsadga erishish uchun mavzuga oid nazariy "
                "ma'lumotlarni o'rganish, asosiy tarkibiy qismlarni "
                "tavsiflash, amaliy jihatlarni ko'rib chiqish hamda "
                "mavjud muammolarni umumlashtirish vazifalari belgilanadi."
            ),
            (
                "Tadqiqot obyekti sifatida {topic} bilan bog'liq "
                "jarayon va tushunchalar, tadqiqot predmeti sifatida "
                "esa ularning xususiyatlari, o'zaro bog'liqligi va "
                "qo'llanish jihatlari qaraladi."
            ),
        ],
        "conclusion": [
            (
                "Mustaqil ish davomida {topic} mavzusi {subject} "
                "fani doirasida nazariy va amaliy jihatdan ko'rib chiqildi. "
                "Mavzuga oid asosiy tushunchalar va ularning o'zaro "
                "bog'liqligi tizimlashtirildi."
            ),
            (
                "Tahlil natijasida mavzuni chuqur o'rganish uchun "
                "nazariy bilimlar bilan bir qatorda amaliy misollar, "
                "taqqoslash va mustaqil tahlildan foydalanish muhimligi "
                "ko'rsatildi."
            ),
            (
                "Umumiy xulosa sifatida, {topic} bo'yicha bilimlarni "
                "yanada mustahkamlash uchun tegishli ilmiy adabiyotlarni "
                "o'rganish, ishonchli ma'lumotlarni solishtirish va "
                "amaliy topshiriqlarni bajarish tavsiya etiladi."
            ),
        ],
        "slides": [
            "Mavzuning dolzarbligi",
            "Asosiy tushunchalar",
            "Nazariy asoslar",
            "Tuzilishi va ishlash prinsipi",
            "Amaliy qo'llanilishi",
            "Afzalliklari",
            "Muammolar va yechimlar",
            "Rivojlanish istiqbollari",
            "Umumiy tahlil",
        ],
        "slide_bullets": [
            "{topic} mavzusining {title} jihati",
            "{subject} fanidagi o'rni va ahamiyati",
            "Asosiy xususiyatlar va e'tibor beriladigan jihatlar",
        ],
        "slide_fact": "",
        "slide_visual": (
            "{title} bo'limi uchun mavzuga mos sxema, "
            "diagramma yoki tasvir tavsiya etiladi."
        ),
        "slide_conclusion": [
            "Mavzuning asosiy jihatlari umumlashtirildi",
            "Nazariy va amaliy ahamiyati ko'rib chiqildi",
            "E'tiboringiz uchun rahmat!",
        ],
    },

    "ru": {
        "aspects": [
            "Теоретические основы и основные понятия",
            "Структура и принципы работы",
            "Практическое применение и анализ",
            "Преимущества и существующие проблемы",
            "Тенденции развития",
            "Направления совершенствования",
        ],
        "subtitles": [
            "Основные понятия и определения",
            "Характеристики и аналитические аспекты",
        ],
        "paragraphs": [
            [
                (
                    "При изучении темы «{topic}» прежде всего важно "
                    "определить её содержание и место в дисциплине "
                    "«{subject}». Рассмотрение данного направления "
                    "помогает систематизировать соответствующие "
                    "теоретические знания."
                ),
                (
                    "Изучение теоретических основ предполагает "
                    "рассмотрение основных терминов, их взаимосвязи "
                    "и области применения. Такой подход формирует "
                    "начальную базу для последующего анализа."
                ),
            ],
            [
                (
                    "Для понимания системы или процесса, связанного "
                    "с темой «{topic}», необходимо рассмотреть его "
                    "составные элементы. Каждый элемент может "
                    "влиять на общий результат."
                ),
                (
                    "При изучении принципов работы анализируются "
                    "входные данные, выполняемые процессы и "
                    "получаемые результаты. Это помогает понять "
                    "общую логику функционирования системы."
                ),
            ],
            [
                (
                    "Практическая значимость темы «{topic}» "
                    "определяется возможностью её применения "
                    "для решения конкретных задач. Практический "
                    "подход предполагает использование теоретических "
                    "знаний в определённых условиях."
                ),
                (
                    "В ходе практического анализа сопоставляются "
                    "поставленная задача, имеющиеся условия "
                    "и ожидаемые результаты. Это позволяет "
                    "выявить полезные стороны темы и вопросы, "
                    "требующие дополнительного изучения."
                ),
            ],
            [
                (
                    "Любая технология или научное направление "
                    "может иметь не только преимущества, но и "
                    "определённые ограничения. Их выявление "
                    "позволяет объективно оценить тему «{topic}»."
                ),
                (
                    "При анализе проблем рассматриваются причины "
                    "их возникновения, область влияния и возможные "
                    "варианты решения. Предлагаемые решения должны "
                    "учитывать реальные условия и доступные ресурсы."
                ),
            ],
            [
                (
                    "Развитие направления «{topic}» связано "
                    "с новыми научными подходами, технологическими "
                    "возможностями и практическими потребностями. "
                    "Эти факторы могут влиять на дальнейшее "
                    "развитие данной области."
                ),
                (
                    "Изучение тенденций развития помогает оценить, "
                    "какие задачи могут стать актуальными в будущем. "
                    "При этом важно сопоставлять накопленный опыт "
                    "и новые подходы."
                ),
            ],
            [
                (
                    "Работа по совершенствованию направления "
                    "«{topic}» начинается с оценки текущего "
                    "состояния. На основе выявленных недостатков "
                    "определяются приоритетные задачи и направления "
                    "дальнейшего развития."
                ),
                (
                    "Предложения по совершенствованию могут "
                    "оцениваться с учётом эффективности, надёжности, "
                    "удобства и экономических факторов. Выбор "
                    "решения зависит от поставленной задачи."
                ),
            ],
        ],
        "intro": [
            (
                "Тема «{topic}» является одним из направлений, "
                "изучаемых в рамках дисциплины «{subject}». "
                "Её рассмотрение помогает понять соответствующие "
                "понятия, процессы и практическое значение."
            ),
            (
                "Актуальность темы проявляется в её связи "
                "с теоретическими знаниями и практическими "
                "задачами. В данной самостоятельной работе "
                "последовательно рассматриваются основные "
                "аспекты выбранного направления."
            ),
            (
                "Цель работы — изучить основные понятия темы "
                "«{topic}», проанализировать их особенности "
                "и сформулировать общие выводы."
            ),
            (
                "Для достижения цели поставлены следующие задачи: "
                "изучить теоретические сведения, описать основные "
                "составные элементы, рассмотреть практические "
                "аспекты и обобщить существующие проблемы."
            ),
            (
                "Объектом изучения являются процессы и понятия, "
                "связанные с темой «{topic}», а предметом — "
                "их характеристики, взаимосвязи и особенности "
                "применения."
            ),
        ],
        "conclusion": [
            (
                "В ходе самостоятельной работы тема «{topic}» "
                "рассмотрена в рамках дисциплины «{subject}» "
                "с теоретической и практической точек зрения. "
                "Основные понятия и их взаимосвязи были "
                "систематизированы."
            ),
            (
                "Проведённый обзор показывает, что для "
                "углублённого изучения темы важно использовать "
                "не только теоретические знания, но и практические "
                "примеры, сравнение и самостоятельный анализ."
            ),
            (
                "В качестве общего вывода рекомендуется "
                "дальнейшее изучение научной литературы, "
                "сопоставление достоверных сведений и выполнение "
                "практических заданий по теме «{topic}»."
            ),
        ],
        "slides": [
            "Актуальность темы",
            "Основные понятия",
            "Теоретические основы",
            "Структура и принцип работы",
            "Практическое применение",
            "Преимущества",
            "Проблемы и решения",
            "Перспективы развития",
            "Общий анализ",
        ],
        "slide_bullets": [
            "Аспект темы «{topic}»: {title}",
            "Место и значение в дисциплине «{subject}»",
            "Основные характеристики и важные особенности",
        ],
        "slide_fact": "",
        "slide_visual": (
            "Для раздела «{title}» рекомендуется схема, "
            "диаграмма или тематическое изображение."
        ),
        "slide_conclusion": [
            "Обобщены основные аспекты темы",
            "Рассмотрено теоретическое и практическое значение",
            "Спасибо за внимание!",
        ],
    },
}


class MockAIProvider(AIProvider):
    name = "mock"
    is_demo = True

    async def generate_essay(
        self,
        req: EssayRequest,
    ) -> EssayContent:

        t = _CONTENT.get(req.language, _CONTENT["uz"])

        values = {
            "topic": req.topic,
            "subject": req.subject,
        }

        # So'ralgan hajmga qarab boblar sonini tanlash.
        if req.pages <= 5:
            chapter_count = 2
        elif req.pages <= 10:
            chapter_count = 3
        elif req.pages <= 15:
            chapter_count = 4
        else:
            chapter_count = 5

        chapters = []

        for i in range(chapter_count):
            aspect = t["aspects"][i % len(t["aspects"])]
            paragraphs = t["paragraphs"][i % len(t["paragraphs"])]

            subsections = []

            for j, subtitle in enumerate(t["subtitles"], 1):
                section_paragraphs = []

                for paragraph in paragraphs:
                    section_paragraphs.append(
                        paragraph.format(**values)
                    )

                subsections.append(
                    Chapter(
                        title=f"{i + 1}.{j}. {subtitle}",
                        paragraphs=section_paragraphs,
                    )
                )

            chapters.append(
                Chapter(
                    title=f"{i + 1}-bob. {aspect}"
                    if req.language == "uz"
                    else f"Глава {i + 1}. {aspect}",
                    paragraphs=[],
                    subsections=subsections,
                )
            )

        introduction = [
            paragraph.format(**values)
            for paragraph in t["intro"]
        ]

        conclusion = [
            paragraph.format(**values)
            for paragraph in t["conclusion"]
        ]

        references = [
            Reference(
                (
                    "[Tekshirilmagan] {subject} faniga oid "
                    "darslik yoki ilmiy maqola uchun namuna o'rni."
                    if req.language == "uz"
                    else "[Не проверено] Место для учебника "
                    "или научной статьи по дисциплине «{subject}»."
                ).format(**values),
                False,
            )
        ]

        return EssayContent(
            topic=req.topic,
            subject=req.subject,
            introduction=introduction,
            chapters=chapters,
            conclusion=conclusion,
            references=references,
            provider=self.name,
            is_demo=True,
            language=req.language,
        )

    async def generate_presentation(
        self,
        req: SlideRequest,
    ) -> PresentationContent:

        t = _CONTENT.get(req.language, _CONTENT["uz"])

        # Titul va yakuniy slayd ham umumiy songa kiradi.

        # Titul va xulosa umumiy slaydlar soniga kiradi.
        if not 2 <= req.slide_count <= 30:
            raise ValueError(
                "Slaydlar soni 2 dan 30 tagacha bo'lishi kerak."
            )

        content_count = req.slide_count - 2

        slides = []

        for index in range(content_count):
            title = t["slides"][index % len(t["slides"])]

            bullets = [
                bullet.format(
                    topic=req.topic,
                    subject=req.subject,
                    title=title,
                )
                for bullet in t["slide_bullets"]
            ]

            slides.append(
                Slide(
                    title=title,
                    bullets=bullets,
                    fact=t["slide_fact"],
                    visual_hint=t["slide_visual"].format(
                        title=title
                    ),
                )
            )

        conclusion = Slide(
            title=(
                "Xulosa"
                if req.language == "uz"
                else "Заключение"
            ),
            bullets=list(t["slide_conclusion"]),
        )

        return PresentationContent(
            topic=req.topic,
            subject=req.subject,
            slides=slides,
            conclusion=conclusion,
            provider=self.name,
            is_demo=True,
            language=req.language,
        )
