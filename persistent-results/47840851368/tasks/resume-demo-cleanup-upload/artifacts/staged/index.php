<?php
// Главная страница Строй Гарант.
// Новые PHP-страницы используют тот же site-header.php и site-footer.php.
define('SG_SITE_BOOTSTRAPPED', true);
$pageTitle = 'Строй Гарант — земляные работы и благоустройство участков под ключ';
$pageDescription = 'Ландшафтный дизайн, земляные работы, дренаж, инженерные коммуникации, озеленение и благоустройство территории под ключ.';
$pageCanonicalUrl = 'https://stroy-garant1.ru/';
$pageStylesheetUrl = '/css/home-projects.css?v=20261207-1';
require __DIR__ . '/site-header.php';
?>
<!-- SG_PHP_HOME_V1 -->
<main id="main">
    <section class="hero" id="top" aria-labelledby="hero-title">
      <img class="hero-photo" src="assets/home-hero-city-improvement-2026.webp" alt="Земляные работы и благоустройство городского двора с мини-экскаватором и многоэтажными домами" width="1672" height="941" fetchpriority="high" decoding="async">
      <div class="wrap hero-inner">
        <div class="hero-copy">
          <div class="eyebrow">Красивые участки начинаются с правильной основы <svg viewBox="0 0 32 32"><path d="M5 26C11 13 18 7 28 5c0 12-6 21-16 22-3 0-5 0-7-1Z"/><path d="M6 27 24 8M15 18l-1-6M20 13l5 1"/></svg></div>
          <h1 id="hero-title">Участок мечты —<br>от земли до идеального <span>сада</span></h1>
          <p class="hero-lead">Земляные работы, озеленение и благоустройство территории — от подготовки грунта до продуманных деталей ландшафта.</p>
          <div class="hero-actions">
            <button class="btn btn--hero" type="button" data-modal-open="callback">Вызвать мастера <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 12h15M13 5l7 7-7 7"/></svg></button>
            <a class="text-link" href="#services">Смотреть услуги <svg class="sg-inline-icon sg-icon-down" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 5v14"/><path d="m19 12-7 7-7-7"/></svg></a>
          </div>
          <div class="hero-tags" aria-label="Основные направления">
            <span class="hero-tag"><span class="hero-tag-icon"><svg viewBox="0 0 24 24"><path d="M4 17h15l2 2H5z"/><path d="M7 17v-5h6l3 5M13 12l3-4 3 2-2 4M16 8l-1-3 3-1 2 4"/><circle cx="8" cy="20" r="1.5"/><circle cx="18" cy="20" r="1.5"/></svg></span>Планировка<br>участка</span>
            <span class="hero-tag"><span class="hero-tag-icon"><svg viewBox="0 0 24 24"><path d="M12 21V8M12 15C7 14 5 10 5 6c4 0 7 3 7 9ZM12 12c0-5 3-8 7-9 0 5-2 9-7 11M7 21c-1-3-3-4-5-5M17 21c1-3 3-4 5-5"/></svg></span>Газон<br>под ключ</span>
            <span class="hero-tag"><span class="hero-tag-icon"><svg viewBox="0 0 24 24"><path d="M12 3C9 8 5 11 5 15a7 7 0 0 0 14 0c0-4-4-7-7-12Z"/><path d="M9 16c.4 1.6 1.5 2.5 3 2.7"/></svg></span>Дренаж<br>и мощение</span>
          </div>
        </div>
      </div>
    </section>

    <section class="intro" id="services" aria-labelledby="services-title">
      <div class="wrap">
        <div class="intro-head">
          <div class="section-title">
            <span class="section-leaf" aria-hidden="true"><svg viewBox="0 0 42 42"><path d="M7 35C14 17 24 8 37 6c0 16-8 28-23 30-3 0-5 0-7-1Z"/><path d="M7 36 31 11M18 24l-1-7M25 17l7 1"/></svg></span>
            <h2 id="services-title">Создаём пространство <span>для жизни</span></h2>
          </div>
          <div class="intro-copy">Продумываем территорию как единое пространство: рельеф, водоотведение, покрытия, газон и растения. Каждый этап работает на общий результат.</div>
          <div class="benefits" aria-label="Принципы работы">
            <div class="benefit"><span class="benefit-icon"><svg viewBox="0 0 24 24"><path d="M20 4C10 4 5 7 4 14c0 3 2 5 5 5 7-1 10-6 11-15Z"/><path d="M4 21c3-6 7-9 13-13"/></svg></span><span>Комплексный<br>подход</span></div>
            <div class="benefit"><span class="benefit-icon"><svg viewBox="0 0 24 24"><path d="M12 3 20 6v6c0 5-3 8-8 10-5-2-8-5-8-10V6l8-3Z"/><path d="m8 12 3 3 5-6"/></svg></span><span>Планирование<br>этапов</span></div>
            <div class="benefit"><span class="benefit-icon"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg></span><span>Внимание<br>к деталям</span></div>
          </div>
        </div>
        <div class="service-grid">
          <article class="service-card"><div class="service-card__image"><img src="assets/urban-service-parent-01-landscape-design-2026.png" alt="Ландшафтный дизайн общественного двора между многоэтажными домами" loading="lazy" decoding="async" width="370" height="498"><span class="service-card__icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M20 4C10 4 5 7 4 14c0 3 2 5 5 5 7-1 10-6 11-15Z"/><path d="M4 21c3-6 7-9 13-13"/></svg></span></div><div class="service-card__body"><span class="service-card__number">01</span><h3>Ландшафтный дизайн</h3><p>Проектирование сада, рельефа и функциональных зон участка.</p><a class="service-card__more" href="/uslugi/landshaftnyy-dizayn/" aria-label="Подробнее: Ландшафтный дизайн" title="Открыть раздел: Ландшафтный дизайн"><span>Подробнее</span><span class="service-card__more-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></article>
          <article class="service-card"><div class="service-card__image"><img src="assets/urban-service-parent-02-landscape-works-2026.png" alt="Земляные работы с компактным экскаватором возле городской многоэтажной застройки" loading="lazy" decoding="async" width="370" height="498"><span class="service-card__icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M4 17h15l2 2H5z"/><path d="M7 17v-5h6l3 5M13 12l3-4 3 2-2 4"/></svg></span></div><div class="service-card__body"><span class="service-card__number">02</span><h3>Ландшафтные работы</h3><p>Планировка территории, подготовка грунта и устройство газона.</p><a class="service-card__more" href="/uslugi/landshaftnye-raboty/" aria-label="Подробнее: Ландшафтные работы" title="Открыть раздел: Ландшафтные работы"><span>Подробнее</span><span class="service-card__more-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></article>
          <article class="service-card"><div class="service-card__image"><img src="assets/urban-service-parent-03-engineering-communications-2026.png" alt="Монтаж инженерных и дренажных коммуникаций в траншее городской улицы" loading="lazy" decoding="async" width="370" height="498"><span class="service-card__icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M12 3C9 8 5 11 5 15a7 7 0 0 0 14 0c0-4-4-7-7-12Z"/></svg></span></div><div class="service-card__body"><span class="service-card__number">03</span><h3>Инженерные коммуникации</h3><p>Дренаж, автополив и решения для отвода дождевой воды.</p><a class="service-card__more" href="/uslugi/inzhenernye-kommunikatsii/" aria-label="Подробнее: Инженерные коммуникации" title="Открыть раздел: Инженерные коммуникации"><span>Подробнее</span><span class="service-card__more-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></article>
          <article class="service-card"><div class="service-card__image"><img src="assets/urban-service-parent-04-greening-2026.png" alt="Озеленение общественной городской территории и посадка уличного дерева" loading="lazy" decoding="async" width="370" height="498"><span class="service-card__icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M12 21V10M12 10C7 9 5 6 5 4c4 0 7 2 7 6ZM12 10c0-4 3-6 7-6 0 4-2 7-7 8Z"/></svg></span></div><div class="service-card__body"><span class="service-card__number">04</span><h3>Озеленение</h3><p>Посадка деревьев, кустарников и создание цветников.</p><a class="service-card__more" href="/uslugi/ozelenenie/" aria-label="Подробнее: Озеленение" title="Открыть раздел: Озеленение"><span>Подробнее</span><span class="service-card__more-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></article>
          <article class="service-card"><div class="service-card__image"><img src="assets/urban-service-parent-05-site-improvement-2026.png" alt="Укладка тротуарной плитки и бордюров на городской пешеходной территории" loading="lazy" decoding="async" width="370" height="498"><span class="service-card__icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z"/></svg></span></div><div class="service-card__body"><span class="service-card__number">05</span><h3>Благоустройство</h3><p>Мощение дорожек, устройство площадок, парковок и отмостки.</p><a class="service-card__more" href="/uslugi/blagoustroystvo/" aria-label="Подробнее: Благоустройство" title="Открыть раздел: Благоустройство"><span>Подробнее</span><span class="service-card__more-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></article>
          <article class="service-card"><div class="service-card__image"><img src="assets/urban-service-parent-06-cleanup-clearing-2026.png" alt="Уборка и расчистка городской строительной площадки после работ" loading="lazy" decoding="async" width="370" height="498"><span class="service-card__icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="m4 18 2 2 12-12-2-2L4 18Z"/><path d="m14 4 2-2 4 4-2 2"/></svg></span></div><div class="service-card__body"><span class="service-card__number">06</span><h3>Уборка и расчистка</h3><p>Расчистка территории, покос, обрезка и уборка растительных отходов.</p><a class="service-card__more" href="/uslugi/uborka-i-raschistka/" aria-label="Подробнее: Уборка и расчистка" title="Открыть раздел: Уборка и расчистка"><span>Подробнее</span><span class="service-card__more-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></article>
          <article class="service-card"><div class="service-card__image"><img src="assets/urban-service-parent-07-demolition-2026.png" alt="Контролируемый демонтаж строения на городской площадке" loading="lazy" decoding="async" width="370" height="498"><span class="service-card__icon" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M4 17h15l2 2H5z"/><path d="M8 17v-4h5l3 4M13 13l4-5 3 2-3 5"/></svg></span></div><div class="service-card__body"><span class="service-card__number">07</span><h3>Снос и демонтаж</h3><p>Демонтаж старых строений, фундаментов и ограждений.</p><a class="service-card__more" href="/uslugi/snos-i-demontazh/" aria-label="Подробнее: Снос и демонтаж" title="Открыть раздел: Снос и демонтаж"><span>Подробнее</span><span class="service-card__more-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></article>
          <article class="service-card"><div class="service-card__image"><img src="assets/urban-service-parent-08-engineering-survey-2026.png" alt="Геодезист выполняет инженерные измерения на городской улице" loading="lazy" decoding="async" width="370" height="498"><span class="service-card__icon" aria-hidden="true"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4M12 8v4l3 2"/></svg></span></div><div class="service-card__body"><span class="service-card__number">08</span><h3>Инженерный замер</h3><p>Геодезические измерения и подготовка данных для планирования.</p><a class="service-card__more" href="/uslugi/inzhenernyy-zamer/" aria-label="Подробнее: Инженерный замер" title="Открыть раздел: Инженерный замер"><span>Подробнее</span><span class="service-card__more-icon" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></article>
          </div>
        <p class="service-links-placeholder" id="service-links-placeholder"><strong>Подробные страницы услуг готовятся.</strong> Пока все пункты каталога ведут на эту заглушку; отдельные страницы и точные адреса добавим после утверждения структуры.</p>
      </div>
    </section>

    <section class="section section--soft" id="approach" aria-labelledby="approach-title">
      <div class="wrap">
        <div class="section-heading">
          <div class="section-kicker">Понятный процесс</div>
          <h2 id="approach-title">От идеи до участка, <span>в котором всё на своём месте</span></h2>
          <p>Хорошее благоустройство начинается не с отдельных работ, а с понимания того, как территория должна выглядеть и использоваться.</p>
        </div>
        <div class="process-grid">
          <article class="process-card"><span class="process-no">01</span><h3>Изучаем участок</h3><p>Учитываем рельеф, состояние грунта, особенности территории и ваши пожелания.</p></article>
          <article class="process-card"><span class="process-no">02</span><h3>Продумываем план</h3><p>Определяем состав работ и последовательность: от подготовки основания до финального озеленения.</p></article>
          <article class="process-card"><span class="process-no">03</span><h3>Создаём пространство</h3><p>Объединяем инженерные решения, покрытия и растения в цельный и удобный участок.</p></article>
        </div>
      </div>
    </section>

    <section class="section" id="projects" aria-labelledby="projects-title">
      <div class="wrap">
        <div class="feature-band">
          <img class="feature-band__photo" src="assets/urban-feature-hardscaping-2026.png" alt="Укладка городской тротуарной плитки и бордюров на общественной пешеходной территории" loading="lazy" decoding="async" width="1672" height="941">
          <div>
            <div class="section-kicker" style="color:var(--lime)">Целостный результат</div>
            <h2 id="projects-title">Благоустройство, которое <span>начинается с деталей</span></h2>
            <p>Ровный рельеф, грамотный дренаж, удобные дорожки и продуманное озеленение дополняют друг друга. Так участок становится красивым, функциональным и комфортным в повседневной жизни.</p>
            <a class="btn" href="#contacts">Обсудить задачу <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 12h15M13 5l7 7-7 7"/></svg></a>
          </div>
          <div class="feature-points">
            <div class="feature-point"><svg viewBox="0 0 24 24"><path d="m4 12 5 5L20 6"/></svg>Единая логика территории</div>
            <div class="feature-point"><svg viewBox="0 0 24 24"><path d="m4 12 5 5L20 6"/></svg>Инженерия и эстетика</div>
            <div class="feature-point"><svg viewBox="0 0 24 24"><path d="m4 12 5 5L20 6"/></svg>Удобство на каждый день</div>
            <div class="feature-point"><svg viewBox="0 0 24 24"><path d="m4 12 5 5L20 6"/></svg>Продуманные материалы</div>
          </div>
        </div>
      </div>
    </section>

    <section class="section section--soft faq-section" id="faq" aria-labelledby="faq-title">
      <div class="wrap faq-grid">
        <div class="faq-intro">
          <div class="section-kicker">Полезно знать</div>
          <h2 id="faq-title">Благоустройство <span>без лишней сложности</span></h2>
          <p>Собрали ответы на вопросы, которые чаще всего возникают перед началом работ на участке.</p>
        </div>
        <div class="faq-list">
          <article class="faq-item"><h3>С чего начинается благоустройство участка?</h3><p>С оценки территории: рельефа, грунта, водоотведения и задач, которые должно решать пространство. После этого проще определить последовательность работ.</p></article>
          <article class="faq-item"><h3>Можно ли заказать только одну услугу?</h3><p>Да. Можно начать с отдельного этапа — например, планировки, дренажа или устройства газона — либо объединить несколько направлений в общий проект.</p></article>
          <article class="faq-item"><h3>Что входит в комплексное благоустройство?</h3><p>В зависимости от участка это могут быть земляные работы, подготовка основания, устройство дорожек, дренаж, газон и озеленение.</p></article>
        </div>
      </div>
    </section>


<section class="section showcase-section" id="works" aria-labelledby="works-title">
  <div class="wrap">
    <div class="showcase-heading">
      <div class="showcase-heading__copy">
        <div class="section-kicker">НАШИ РАБОТЫ</div>
        <h2 id="works-title">Фотогалерея <span>выполненных работ</span></h2>
        <p>Фотографии выполненных работ собраны в отдельной галерее.</p>
      </div>
    </div>
    <div class="showcase-footer">
      <span>Фотографии объектов и рабочих процессов</span>
      <a class="btn btn--shine" href="/raboty/"><span>Открыть фотогалерею</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h15M13 5l7 7-7 7"/></svg></a>
    </div>
  </div>
</section>

<section class="section section--soft review-section" id="reviews" aria-labelledby="reviews-title">
  <div class="wrap">
    <div class="showcase-heading">
      <div class="showcase-heading__copy">
        <div class="section-kicker">ОТЗЫВЫ КЛИЕНТОВ</div>
        <h2 id="reviews-title">Отзывы клиентов</h2>
        <p>Пока нет опубликованных отзывов.</p>
      </div>
    </div>
    <div class="showcase-footer">
      <span>Связаться с компанией</span>
      <a class="btn btn--shine" href="/kontakty/"><span>Контакты</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h15M13 5l7 7-7 7"/></svg></a>
    </div>
  </div>
</section>

<section class="section company-section" id="about" aria-labelledby="about-title"><div class="wrap"><div class="company-card">
<div class="company-visual"><img src="assets/urban-feature-hardscaping-2026.png" alt="Городская пешеходная зона с мощёной дорожкой и благоустроенными зелёными полосами" loading="lazy" decoding="async" width="1536" height="1024"><div class="company-visual__shade"></div><div class="company-visual__caption"><span>СТРОЙ ГАРАНТ</span><strong>От первого плана<br>до продуманного сада</strong></div><div class="company-visual__seal" aria-hidden="true"><svg viewBox="0 0 48 48"><path d="M8 37C17 17 28 8 41 7 40 23 30 37 15 39c-3 0-5-.5-7-2Z"/><path d="M8 39 34 12M21 25l-1-8M29 17l7 1"/></svg></div></div>
<div class="company-copy"><div class="section-kicker">О компании</div><h2 id="about-title">Строй Гарант — <span>пространство, продуманное до деталей</span></h2>
<p>Помогаем комплексно обустроить участок: от планировки территории и инженерных коммуникаций до мощения, озеленения и финальных деталей сада.</p>
<p>Рассматриваем территорию как единое пространство. Учитываем рельеф, водоотведение, покрытия, функциональные зоны и растения, чтобы этапы работ дополняли друг друга.</p>
<div class="company-points"><div><span class="company-point-icon"><svg class="sg-inline-icon sg-icon-check" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m5 12 4 4L19 6"/></svg></span><span>Ландшафтные и земляные работы</span></div><div><span class="company-point-icon"><svg class="sg-inline-icon sg-icon-check" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m5 12 4 4L19 6"/></svg></span><span>Дренаж и инженерные коммуникации</span></div><div><span class="company-point-icon"><svg class="sg-inline-icon sg-icon-check" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m5 12 4 4L19 6"/></svg></span><span>Мощение и благоустройство</span></div><div><span class="company-point-icon"><svg class="sg-inline-icon sg-icon-check" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m5 12 4 4L19 6"/></svg></span><span>Озеленение и посадки</span></div></div>
<a class="btn btn--shine" href="#contacts"><span>Подробнее</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h15M13 5l7 7-7 7"/></svg></a></div>
</div></div></section>    <section class="contact-section" id="contacts" aria-labelledby="contacts-title">
      <div class="wrap">
        <div class="contact-panel">
          <div>
            <h2 id="contacts-title">Поговорим о вашем участке?</h2>
            <p>Расскажите, каким вы хотите видеть пространство. Вместе определим, с чего начать и какие работы помогут прийти к нужному результату.</p>
            <div class="contact-note">Оставьте заявку — обсудим вашу задачу, этапы работ и удобное время для связи.</div>
          </div>
          <button class="btn" type="button" data-modal-open="callback">Вызвать мастера <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 12h15M13 5l7 7-7 7"/></svg></button>
        </div>
      </div>
    </section>
  </main>
<?php
require __DIR__ . '/site-footer.php';
?>
