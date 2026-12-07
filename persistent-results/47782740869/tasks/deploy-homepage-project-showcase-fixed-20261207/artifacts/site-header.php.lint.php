<?php
// Общая шапка. Страница должна определить SG_SITE_BOOTSTRAPPED и SEO-переменные до подключения.
if (!defined('SG_SITE_BOOTSTRAPPED') || SG_SITE_BOOTSTRAPPED !== true) {
    http_response_code(404);
    exit;
}
$sgPageTitle = (isset($pageTitle) && is_string($pageTitle))
    ? $pageTitle
    : 'Строй Гарант — земляные работы и благоустройство участков под ключ';
$sgPageDescription = (isset($pageDescription) && is_string($pageDescription))
    ? $pageDescription
    : 'Земляные работы, ландшафтный дизайн, инженерные коммуникации и благоустройство участков под ключ.';
$sgCanonicalUrl = (isset($pageCanonicalUrl) && is_string($pageCanonicalUrl))
    ? $pageCanonicalUrl
    : 'https://stroy-garant1.ru/';
?>
<!doctype html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#082719">
  <meta name="description" content="<?= htmlspecialchars($sgPageDescription, ENT_QUOTES | ENT_SUBSTITUTE, "UTF-8") ?>">
  <meta name="robots" content="<?= htmlspecialchars((isset($pageRobots) && is_string($pageRobots)) ? $pageRobots : 'index,follow,max-image-preview:large', ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8') ?>">
  <link rel="canonical" href="<?= htmlspecialchars($sgCanonicalUrl, ENT_QUOTES | ENT_SUBSTITUTE, "UTF-8") ?>">
  <?php if (isset($pageHeroImage) && is_string($pageHeroImage) && preg_match('~^/assets/[A-Za-z0-9._/-]+$~', $pageHeroImage)): ?>
  <link rel="preload" as="image" href="<?= htmlspecialchars($pageHeroImage, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8') ?>" fetchpriority="high">
  <?php endif; ?>
  <link rel="icon" href="/favicon.ico" sizes="any">
  <link rel="icon" type="image/png" sizes="256x256" href="/assets/favicon-256.png">
  <link rel="apple-touch-icon" sizes="256x256" href="/assets/favicon-256.png">
  <meta property="og:type" content="website">
  <meta property="og:locale" content="ru_RU">
  <meta property="og:site_name" content="Строй Гарант">
  <meta property="og:title" content="<?= htmlspecialchars($sgPageTitle, ENT_QUOTES | ENT_SUBSTITUTE, "UTF-8") ?>">
  <meta property="og:description" content="<?= htmlspecialchars($sgPageDescription, ENT_QUOTES | ENT_SUBSTITUTE, "UTF-8") ?>">  <?php if (isset($pageSocialImage) && is_string($pageSocialImage) && preg_match('~^/assets/[A-Za-z0-9._/-]+$~', $pageSocialImage)): ?>
  <meta property="og:image" content="https://stroy-garant1.ru<?= htmlspecialchars($pageSocialImage, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8') ?>">
  <meta property="og:image:alt" content="<?= htmlspecialchars((isset($pageSocialImageAlt) && is_string($pageSocialImageAlt) && trim($pageSocialImageAlt) !== '') ? $pageSocialImageAlt : $sgPageTitle, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8') ?>">
  <meta name="twitter:image" content="https://stroy-garant1.ru<?= htmlspecialchars($pageSocialImage, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8') ?>">
  <?php endif; ?>

  <title><?= htmlspecialchars($sgPageTitle, ENT_QUOTES | ENT_SUBSTITUTE, "UTF-8") ?></title>
  <style>
    :root {
      --forest: #082719;
      --forest-2: #103c25;
      --leaf: #5b9e16;
      --leaf-2: #78b51b;
      --lime: #d9f53c;
      --lime-soft: #eff8bd;
      --ink: #172e22;
      --muted: #748278;
      --line: #e7eee5;
      --paper: #ffffff;
      --wash: #f6f9f3;
      --shadow: 0 16px 38px rgba(16, 44, 27, .09);
      --radius: 18px;
      --wrap: min(1440px, calc(100% - 64px));
    }
    * { box-sizing: border-box; }
    html { scroll-behavior: smooth; }
    body { margin: 0; color: var(--ink); background: var(--paper); font-family: Inter, Manrope, -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif; -webkit-font-smoothing: antialiased; }
    img { display: block; max-width: 100%; }
    a { color: inherit; text-decoration: none; }
    a:focus-visible { outline: 3px solid var(--leaf); outline-offset: 4px; border-radius: 8px; }
    .skip-link { position: fixed; top: 10px; left: 10px; z-index: 20; padding: 12px 16px; background: var(--lime); color: var(--forest); transform: translateY(-160%); border-radius: 8px; font-weight: 800; }
    .skip-link:focus { transform: translateY(0); }
    .wrap { width: var(--wrap); margin: 0 auto; }
    .site-header { position: relative; z-index: 5; background: rgba(255,255,255,.97); border-bottom: 1px solid rgba(8,39,25,.06); }
    .header-inner { min-height: 82px; display: flex; align-items: center; justify-content: space-between; gap: 28px; }
    .brand { display: inline-flex; align-items: center; gap: 12px; min-width: 230px; }
    .brand-mark { width: 46px; height: 46px; display: grid; place-items: center; color: var(--leaf); }
    .brand-mark svg { width: 46px; height: 46px; }
    .brand-name { display: block; color: #0c2d1d; font-size: 23px; line-height: 1.05; font-weight: 850; letter-spacing: -.8px; }
    .brand-note { display: block; margin-top: 5px; color: #65756a; font-size: 11px; line-height: 1.2; letter-spacing: .01em; }
    .main-nav { display: flex; align-items: center; justify-content: center; gap: clamp(18px, 2.2vw, 36px); flex: 1; }
    .main-nav a { color: #1d3428; font-size: 13px; font-weight: 700; white-space: nowrap; transition: color .2s ease; }
    .main-nav a:hover { color: var(--leaf); }

    .header-inner { position: relative; }
    .nav-services { position: static; }
    .nav-services > summary { display: inline-flex; align-items: center; gap: 7px; color: #1d3428; font-size: 13px; font-weight: 800; white-space: nowrap; cursor: pointer; list-style: none; transition: color .2s ease; }
    .nav-services > summary::-webkit-details-marker { display: none; }
    .nav-services > summary::marker { content: ""; }
    .nav-services > summary:hover, .nav-services[open] > summary { color: var(--leaf); }
    .nav-chevron { width: 14px; height: 14px; transition: transform .22s ease; }
    .nav-services[open] .nav-chevron { transform: rotate(180deg); }
    .mega-menu { position: absolute; z-index: 30; top: calc(100% - 1px); left: 50%; width: min(1320px, calc(100vw - 48px)); max-height: min(78vh, 760px); overflow: auto; overscroll-behavior: contain; transform: translate(-50%, 10px); padding: 0 26px 18px; border: 1px solid rgba(12, 57, 30, .1); border-radius: 0 0 24px 24px; background: rgba(255,255,255,.985); box-shadow: 0 28px 80px rgba(5, 33, 18, .2); opacity: 0; visibility: hidden; pointer-events: none; transition: opacity .2s ease, transform .2s ease, visibility .2s ease; backdrop-filter: blur(18px); }
    .nav-services[open] > .mega-menu { opacity: 1; visibility: visible; pointer-events: auto; transform: translate(-50%, 0); }
    .mega-menu__top { display: flex; align-items: center; justify-content: space-between; gap: 22px; margin: 0 -26px 20px; padding: 22px 28px; color: #fff; background: radial-gradient(circle at 88% 12%, rgba(217,245,60,.23), transparent 25%), linear-gradient(110deg, #082719, #174b2a); }
    .mega-menu__intro { display: grid; gap: 5px; }
    .mega-menu__eyebrow { color: var(--lime); font-size: 10px; font-weight: 900; letter-spacing: .16em; text-transform: uppercase; }
    .mega-menu__intro strong { color: #fff; font-size: 19px; line-height: 1.15; letter-spacing: -.3px; }
    .mega-menu__intro > span:last-child { color: rgba(255,255,255,.7); font-size: 11px; line-height: 1.4; }
    .mega-menu__all { flex: none; display: inline-flex; align-items: center; gap: 14px; padding: 12px 17px; border-radius: 999px; background: var(--lime); color: var(--forest); font-size: 11px; font-weight: 900; box-shadow: 0 8px 24px rgba(217,245,60,.16); transition: transform .2s ease, background .2s ease; }
    .mega-menu__all:hover { transform: translateY(-2px); background: #e6fb58; }
    .mega-menu__all span { font-size: 16px; }
    .mega-menu__grid { display: grid; grid-template-columns: repeat(4, minmax(0,1fr)); gap: 24px; align-items: start; }
    .mega-menu__column { min-width: 0; display: grid; gap: 22px; }
    .mega-category { position: relative; min-width: 0; padding: 0 0 18px; border-bottom: 1px solid #e8efe4; }
    .mega-category:last-child { border-bottom: 0; }
    .mega-category h3 { display: flex; align-items: flex-start; gap: 10px; margin: 0 0 13px; color: #102f1e; font-size: 14px; line-height: 1.3; font-weight: 900; }
    .mega-category h3::before { content: ""; flex: none; width: 7px; height: 7px; margin-top: 5px; border-radius: 50%; background: var(--leaf); box-shadow: 0 0 0 4px #f0f7e9; }
    .mega-category h3 a:hover { color: var(--leaf); }
    .mega-subgroup { margin-top: 12px; }
    .mega-subgroup h4 { margin: 0 0 7px 17px; color: #7e8d81; font-size: 9px; line-height: 1.25; font-weight: 900; letter-spacing: .105em; text-transform: uppercase; }
    .mega-subgroup ul { display: grid; gap: 3px; margin: 0; padding: 0 0 0 17px; list-style: none; }
    .mega-subgroup li a { display: block; padding: 4px 7px; border-radius: 7px; color: #526457; font-size: 10px; line-height: 1.32; transition: color .16s ease, background .16s ease, transform .16s ease; }
    .mega-subgroup li a::after { content: none; }
    .mega-subgroup li a:hover { color: #245c23; background: #f3f8ec; transform: translateX(2px); }
    .mega-subgroup li a:hover::after { opacity: 1; transform: translate(0, 0); }
    .mega-menu__bottom { display: flex; align-items: center; gap: 10px; margin: 16px -6px 0; padding: 12px 14px; border: 1px solid #e7efdf; border-radius: 13px; background: linear-gradient(95deg, #f8fbf3, #fff); color: #6a796d; font-size: 10px; }
    .mega-menu__leaf { display: grid; place-items: center; width: 25px; height: 25px; flex: none; border-radius: 50%; background: #eaf5dd; color: var(--leaf); font-size: 14px; }
    .mega-menu__bottom a { display: inline-flex; align-items: center; gap: 8px; margin-left: auto; color: #2e741c; font-weight: 900; white-space: nowrap; }
    .mega-menu__bottom a:hover { color: var(--forest); }
    .service-links-placeholder { margin-top: 22px; padding: 15px 20px; border: 1px dashed #cbdcbd; border-radius: 14px; background: #fbfdf8; color: #67776b; font-size: 12px; line-height: 1.5; }
    .service-links-placeholder strong { color: #244b2c; }

    .header-action { display: flex; align-items: center; gap: 18px; }
    .contact-mini { display: flex; align-items: center; gap: 9px; color: var(--forest); }
    .contact-mini svg { width: 23px; height: 23px; color: var(--leaf); flex: none; }
    .contact-mini strong { display: block; font-size: 12px; line-height: 1.25; }
    .contact-mini span { display: block; margin-top: 3px; color: var(--muted); font-size: 10px; }
    .btn { min-height: 48px; display: inline-flex; align-items: center; justify-content: center; gap: 13px; padding: 0 24px; border: 0; border-radius: 999px; background: var(--lime); color: #162818; font-size: 13px; font-weight: 850; box-shadow: 0 8px 20px rgba(195,225,38,.22); transition: transform .2s ease, box-shadow .2s ease, background .2s ease; }
    .btn:hover { transform: translateY(-2px); background: #e3fa52; box-shadow: 0 12px 24px rgba(195,225,38,.3); }
    .btn svg { width: 16px; height: 16px; }
    .hero { min-height: 420px; position: relative; overflow: hidden; background: var(--forest); isolation: isolate; }
    .hero-photo { position: absolute; z-index: -2; inset: 0; width: 100%; height: 100%; object-fit: cover; object-position: center 54%; }
    .hero::before { content: ""; position: absolute; z-index: -1; inset: 0; background: linear-gradient(90deg, rgba(3,27,15,.97) 0%, rgba(3,27,15,.88) 27%, rgba(3,27,15,.55) 47%, rgba(3,27,15,.05) 72%, rgba(3,27,15,0) 100%), linear-gradient(0deg, rgba(3,24,13,.4), transparent 34%); }
    .hero-inner { min-height: 420px; display: flex; align-items: center; padding: 46px 0 50px; }
    .hero-copy { width: min(670px, 58%); color: #fff; padding-left: 35px; }
    .eyebrow { display: inline-flex; align-items: center; gap: 10px; margin-bottom: 16px; color: var(--lime); font-family: Georgia, serif; font-size: 20px; font-style: italic; line-height: 1.15; transform: rotate(-2deg); }
    .eyebrow svg { width: 32px; height: 32px; stroke: var(--lime); stroke-width: 1.5; fill: none; }
    h1 { max-width: 670px; margin: 0; font-size: clamp(38px, 4.2vw, 62px); line-height: .99; letter-spacing: -1.7px; font-weight: 900; }
    h1 span { color: var(--lime); }
    .hero-lead { max-width: 510px; margin: 18px 0 24px; color: rgba(255,255,255,.93); font-size: 18px; line-height: 1.45; font-weight: 500; }
    .hero-actions { display: flex; align-items: center; flex-wrap: wrap; gap: 18px; }
    .btn--hero { min-height: 54px; padding: 0 28px; font-size: 14px; }
    .text-link { display: inline-flex; align-items: center; gap: 8px; color: rgba(255,255,255,.92); font-size: 13px; font-weight: 750; }
    .text-link:hover { color: var(--lime); }
    .hero-tags { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 26px; }
    .hero-tag { min-height: 48px; display: inline-flex; align-items: center; gap: 10px; padding: 6px 15px 6px 7px; border: 1px solid rgba(217,245,60,.2); border-radius: 999px; background: rgba(5,35,19,.58); color: #fff; font-size: 11px; line-height: 1.25; font-weight: 750; backdrop-filter: blur(8px); }
    .hero-tag-icon { width: 36px; height: 36px; display: grid; place-items: center; border: 1px solid var(--lime); border-radius: 50%; color: var(--lime); }
    .hero-tag-icon svg { width: 21px; height: 21px; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
    .intro { position: relative; z-index: 1; margin-top: -1px; padding: 72px 0 84px; background: var(--paper); }
    .intro::before { content: ""; position: absolute; z-index: -1; left: -3%; top: -34px; width: 106%; height: 72px; border-radius: 50% 50% 0 0 / 100% 100% 0 0; background: var(--paper); }
    .intro-head { display: grid; grid-template-columns: minmax(300px, .95fr) minmax(260px, 1fr) minmax(350px, 1.05fr); align-items: center; gap: 30px; margin-bottom: 28px; }
    .section-title { display: flex; align-items: center; gap: 18px; }
    .section-leaf { width: 42px; height: 42px; color: var(--leaf-2); flex: none; }
    .section-leaf svg { width: 100%; height: 100%; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
    h2 { margin: 0; color: #112d1f; font-size: clamp(26px, 2.3vw, 36px); line-height: 1.04; letter-spacing: -1px; font-weight: 900; }
    h2 span { display: block; color: var(--leaf); }
    .intro-copy { max-width: 440px; padding-left: 28px; border-left: 1px solid #dfe9d9; color: #77877c; font-size: 13px; line-height: 1.55; }
    .benefits { display: flex; align-items: center; justify-content: space-between; gap: 14px; }
    .benefit { min-width: 0; display: flex; align-items: center; gap: 10px; padding-right: 14px; border-right: 1px solid #e1eadc; }
    .benefit:last-child { padding-right: 0; border: 0; }
    .benefit-icon { width: 40px; height: 40px; flex: none; display: grid; place-items: center; border-radius: 50%; background: #f6faf1; color: var(--leaf); }
    .benefit-icon svg { width: 22px; height: 22px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
    .benefit span:last-child { color: #32493a; font-size: 10px; line-height: 1.35; font-weight: 750; }
    .service-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 18px; }
    .service-card { min-width: 0; overflow: hidden; border: 1px solid rgba(15,57,31,.05); border-radius: 15px; background: #fff; box-shadow: 0 9px 24px rgba(18,44,27,.07); transition: transform .25s ease, box-shadow .25s ease; }
    .service-card:hover { transform: translateY(-5px); box-shadow: 0 18px 32px rgba(18,44,27,.13); }
    .service-card__image { height: 280px; position: relative; background: #dfe9d8; }
    .service-card__image img { width: 100%; height: 100%; object-fit: cover; }
    .service-card__icon { position: absolute; left: 16px; bottom: -16px; width: 42px; height: 42px; display: grid; place-items: center; border: 3px solid white; border-radius: 50%; background: var(--forest); color: var(--lime); box-shadow: 0 4px 12px rgba(0,0,0,.12); }
    .service-card__icon svg { width: 22px; height: 22px; fill: none; stroke: currentColor; stroke-width: 1.6; stroke-linecap: round; stroke-linejoin: round; }
    .service-card__body { min-height: 158px; position: relative; padding: 24px 18px 20px; }
    .service-card__number { position: absolute; top: 17px; right: 16px; color: #dce8d6; font-size: 11px; font-weight: 850; }
    .service-card h3 { margin: 0 24px 8px 0; color: #143522; font-size: 16px; line-height: 1.2; font-weight: 850; }
    .service-card p { max-width: 220px; margin: 0; color: #68786d; font-size: 11px; line-height: 1.48; }
    .round-link { position: absolute; right: 16px; bottom: 17px; width: 32px; height: 32px; display: grid; place-items: center; border-radius: 50%; background: var(--leaf); color: #fff; font-size: 18px; font-weight: 800; transition: background .2s ease, transform .2s ease; }
    .round-link:hover { background: var(--forest); transform: rotate(45deg); }
    .section { padding: 88px 0; }
    .section--soft { background: var(--wash); }
    .section-kicker { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; color: var(--leaf); font-size: 11px; font-weight: 900; text-transform: uppercase; letter-spacing: .13em; }
    .section-kicker::before { content: ""; width: 26px; height: 1px; background: var(--leaf); }
    .section-heading { max-width: 710px; margin-bottom: 36px; }
    .section-heading p { margin: 14px 0 0; color: var(--muted); font-size: 15px; line-height: 1.65; }
    .process-grid { display: grid; grid-template-columns: repeat(3,1fr); gap: 18px; }
    .process-card { position: relative; min-height: 205px; padding: 28px; border: 1px solid #e4ecdf; border-radius: var(--radius); background: #fff; }
    .process-no { display: inline-flex; width: 42px; height: 42px; align-items: center; justify-content: center; border-radius: 50%; background: var(--lime-soft); color: var(--leaf); font-size: 13px; font-weight: 900; }
    .process-card h3 { margin: 22px 0 8px; font-size: 18px; color: var(--forest); }
    .process-card p { margin: 0; max-width: 330px; color: var(--muted); font-size: 13px; line-height: 1.6; }
    .process-card::after { content: ""; position: absolute; top: 48px; right: -17px; width: 32px; height: 1px; background: #c9d8c0; }
    .process-card:last-child::after { display: none; }
    .feature-band { position: relative; overflow: hidden; display: grid; grid-template-columns: 1.05fr .95fr; align-items: center; gap: 34px; padding: 54px; border-radius: 26px; color: #fff; background: var(--forest); }
    .feature-band::before { content: ""; position: absolute; inset: 0; background: linear-gradient(90deg, rgba(4,31,17,.97) 0%, rgba(4,31,17,.88) 48%, rgba(4,31,17,.35) 100%); }
    .feature-band > * { position: relative; z-index: 1; }
    .feature-band h2 { color: #fff; }
    .feature-band p { max-width: 550px; margin: 16px 0 24px; color: rgba(255,255,255,.78); font-size: 14px; line-height: 1.65; }
    .feature-band__photo { position: absolute; inset: 0 0 0 auto; z-index: 0; width: 55%; height: 100%; object-fit: cover; object-position: right center; }
    .feature-points { display: grid; grid-template-columns: repeat(2,1fr); gap: 12px; }
    .feature-point { display: flex; align-items: center; gap: 10px; padding: 14px; border: 1px solid rgba(255,255,255,.18); border-radius: 13px; background: rgba(255,255,255,.07); color: #f7fff0; font-size: 12px; font-weight: 750; }
    .feature-point svg { width: 20px; height: 20px; flex: none; color: var(--lime); fill: none; stroke: currentColor; stroke-width: 1.8; }
    .faq-grid { display: grid; grid-template-columns: .8fr 1.2fr; gap: 70px; }
    .faq-intro p { color: var(--muted); font-size: 14px; line-height: 1.65; }
    .faq-list { border-top: 1px solid var(--line); }
    .faq-item { padding: 20px 0; border-bottom: 1px solid var(--line); }
    .faq-item h3 { margin: 0 0 8px; color: var(--forest); font-size: 16px; }
    .faq-item p { margin: 0; color: var(--muted); font-size: 13px; line-height: 1.65; }
    .contact-section { padding: 0 0 80px; }
    .contact-panel { display: flex; align-items: center; justify-content: space-between; gap: 28px; padding: 36px 42px; border: 1px solid #e6eedf; border-radius: 22px; background: linear-gradient(115deg,#f8fbf3,#fff); }
    .contact-panel h2 { font-size: clamp(24px, 2.2vw, 32px); }
    .contact-panel p { max-width: 620px; margin: 10px 0 0; color: var(--muted); font-size: 13px; line-height: 1.55; }
    .contact-note { margin-top: 14px; color: #819087; font-size: 11px; }
    .site-footer { padding: 28px 0; background: #061f14; color: rgba(255,255,255,.78); }
    .footer-inner { display: flex; align-items: center; justify-content: space-between; gap: 20px; }
    .footer-brand { color: #fff; font-size: 16px; font-weight: 850; }
    .footer-text { margin-top: 5px; color: rgba(255,255,255,.58); font-size: 11px; }
    .footer-nav { display: flex; flex-wrap: wrap; gap: 18px; font-size: 11px; }
    .footer-nav a:hover { color: var(--lime); }
    .footer-bottom { margin-top: 24px; padding-top: 18px; border-top: 1px solid rgba(255,255,255,.12); color: rgba(255,255,255,.44); font-size: 10px; }
    @media (max-width: 1180px) {
      :root { --wrap: min(100% - 48px, 1120px); }
      .brand { min-width: 190px; } .brand-name { font-size: 20px; }
      .main-nav { gap: 17px; } .main-nav a { font-size: 12px; }
      .contact-mini { display: none; }
      .intro-head { grid-template-columns: 1fr 1fr; } .benefits { grid-column: 1 / -1; justify-content: flex-start; }
      .service-grid { grid-template-columns: repeat(3,1fr); }
      .service-card__image { height: 230px; }
    }
    @media (max-width: 760px) {
      :root { --wrap: calc(100% - 36px); }
      .header-inner { min-height: 74px; gap: 14px; flex-wrap: wrap; padding: 12px 0; }
      .brand { min-width: 0; flex: 1; } .brand-mark { width: 39px; height: 39px; } .brand-mark svg { width: 39px; height: 39px; } .brand-name { font-size: 18px; } .brand-note { font-size: 9px; }
      .header-action .btn { min-height: 42px; padding: 0 16px; font-size: 11px; }
      .main-nav { order: 3; width: 100%; justify-content: flex-start; gap: 22px; overflow-x: auto; padding: 6px 0 2px; scrollbar-width: none; } .main-nav::-webkit-scrollbar { display:none; } .main-nav a { font-size: 11px; }
      .hero { min-height: 590px; } .hero-inner { min-height: 590px; align-items: flex-start; padding: 56px 0 46px; }
      .hero-photo { object-position: 58% center; } .hero::before { background: linear-gradient(90deg,rgba(3,27,15,.92),rgba(3,27,15,.68) 65%,rgba(3,27,15,.23)),linear-gradient(0deg,rgba(3,27,15,.45),transparent 60%); }
      .hero-copy { width: 100%; padding-left: 0; } .eyebrow { font-size: 17px; } h1 { max-width: 560px; font-size: clamp(38px, 10vw, 54px); } .hero-lead { max-width: 420px; font-size: 15px; }
      .hero-tags { gap: 8px; margin-top: 25px; } .hero-tag { font-size: 10px; padding-right: 12px; }
      .intro { padding: 62px 0 62px; } .intro::before { top: -24px; height: 48px; }
      .intro-head { grid-template-columns: 1fr; gap: 18px; } .intro-copy { padding: 0 0 0 18px; } .benefits { display: grid; grid-template-columns: repeat(3,1fr); gap: 10px; } .benefit { padding: 0; border: 0; gap: 7px; align-items: flex-start; } .benefit-icon { width: 34px; height: 34px; } .benefit span:last-child { font-size: 9px; }
      .service-grid { grid-template-columns: repeat(2,minmax(0,1fr)); gap: 10px; } .service-card__image { height: 190px; } .service-card__icon { width: 36px; height: 36px; left: 10px; } .service-card__body { min-height: 145px; padding: 23px 12px 16px; } .service-card h3 { font-size: 14px; margin-right: 0; } .service-card p { font-size: 10px; padding-right: 10px; } .service-card__number { top: 10px; right: 12px; } .round-link { width: 28px; height: 28px; right: 10px; bottom: 10px; }
      .section { padding: 64px 0; } .section-heading { margin-bottom: 24px; } .section-heading p { font-size: 13px; }
      .process-grid { grid-template-columns: 1fr; gap: 10px; } .process-card { min-height: 0; padding: 22px; } .process-card h3 { margin-top: 15px; } .process-card::after { display: none; }
      .feature-band { grid-template-columns: 1fr; gap: 25px; padding: 30px 22px; border-radius: 20px; } .feature-band__photo { width: 100%; opacity: .38; } .feature-band::before { background: linear-gradient(90deg,rgba(4,31,17,.94),rgba(4,31,17,.7)); } .feature-band p { font-size: 13px; } .feature-points { grid-template-columns: 1fr 1fr; } .feature-point { padding: 12px 10px; font-size: 10px; }
      .faq-grid { grid-template-columns: 1fr; gap: 22px; } .faq-item { padding: 16px 0; } .faq-item h3 { font-size: 14px; } .faq-item p { font-size: 12px; }
      .contact-section { padding-bottom: 56px; } .contact-panel { align-items: flex-start; flex-direction: column; padding: 26px 22px; } .contact-panel .btn { width: 100%; }
      .footer-inner { align-items: flex-start; flex-direction: column; } .footer-nav { gap: 14px; }
    }

    @media (max-width: 1180px) {
      .mega-menu { width: min(1080px, calc(100vw - 40px)); }
      .mega-menu__grid { grid-template-columns: repeat(3, minmax(0,1fr)); gap: 18px; }
    }
    @media (max-width: 760px) {
      .main-nav { overflow: visible; flex-wrap: wrap; align-items: center; gap: 15px 20px; }
      .nav-services > summary { font-size: 11px; }
      .mega-menu { position: absolute; top: calc(100% - 1px); left: 0; width: calc(100vw - 28px); max-height: 72vh; padding: 0 14px 14px; border-radius: 0 0 18px 18px; transform: translateY(8px); }
      .nav-services[open] > .mega-menu { transform: translateY(0); }
      .mega-menu__top { align-items: flex-start; flex-direction: column; gap: 12px; margin: 0 -14px 14px; padding: 18px 17px; }
      .mega-menu__intro strong { font-size: 16px; }
      .mega-menu__grid { grid-template-columns: repeat(2, minmax(0,1fr)); gap: 14px 12px; }
      .mega-menu__column { gap: 16px; }
      .mega-category h3 { font-size: 12px; }
      .mega-subgroup h4 { margin-left: 12px; font-size: 8px; }
      .mega-subgroup ul { padding-left: 12px; }
      .mega-subgroup li a { padding: 4px 5px; font-size: 9px; }
      .mega-menu__bottom { align-items: flex-start; flex-wrap: wrap; margin-top: 12px; }
      .mega-menu__bottom a { margin-left: 34px; }
    }
    @media (max-width: 430px) {
      .mega-menu { width: calc(100vw - 20px); }
      .mega-menu__grid { grid-template-columns: 1fr; }
      .mega-menu__column { gap: 14px; }
      .mega-menu__bottom { font-size: 9px; }
    }

    @media (max-width: 390px) {
      .header-action .btn { padding: 0 12px; } .brand-name { font-size: 16px; } .brand-note { font-size: 8px; }
      .hero { min-height: 640px; } .hero-inner { min-height: 640px; } .hero-actions { align-items: flex-start; flex-direction: column; }
      .service-grid { grid-template-columns: 1fr; } .service-card__image { height: 180px; } .service-card__body { min-height: 120px; }
      .benefits { grid-template-columns: 1fr; }
    }
    @media (prefers-reduced-motion: reduce) {
      html { scroll-behavior: auto; } *, *::before, *::after { transition-duration: .01ms !important; animation-duration: .01ms !important; animation-iteration-count: 1 !important; }
    }
  
.feature-points .feature-point{padding:14px 16px;border:1px solid rgba(255,255,255,.25);border-radius:14px;color:#fff;background:rgba(3,25,15,.76);box-shadow:0 10px 28px rgba(0,0,0,.18),inset 0 1px 0 rgba(255,255,255,.12);backdrop-filter:blur(14px) saturate(135%);-webkit-backdrop-filter:blur(14px) saturate(135%);font-size:13px;line-height:1.35;font-weight:800}
.feature-points .feature-point svg{flex:0 0 21px;width:21px;height:21px}
.intro-copy{font-size:clamp(14px,1vw,16px);line-height:1.7}.service-card p{font-size:13px;line-height:1.58;max-width:270px}.service-card__body{min-height:164px}
.section-heading p,.feature-band p{font-size:16px;line-height:1.72}.process-card p,.faq-item p,.faq-intro p{font-size:15px;line-height:1.72}.mega-subgroup li a{font-size:11px;line-height:1.5}
.service-card{position:relative;overflow:hidden;isolation:isolate;transition:transform .28s ease,box-shadow .28s ease}
.service-card::after{content:"";position:absolute;z-index:4;top:-25%;bottom:-25%;left:-72%;width:48%;pointer-events:none;opacity:0;transform:skewX(-20deg);background:linear-gradient(105deg,transparent 0%,rgba(255,255,255,.08) 28%,rgba(255,255,255,.62) 50%,rgba(255,255,255,.1) 72%,transparent 100%)}
.service-card:hover{transform:translateY(-5px);box-shadow:0 22px 48px rgba(8,39,25,.16)}.service-card:hover::after{opacity:1;animation:service-card-sweep .9s ease forwards}
@keyframes service-card-sweep{from{left:-72%}to{left:135%}}
.showcase-section,.review-section{padding-top:78px;padding-bottom:82px}.showcase-heading{display:flex;align-items:flex-end;justify-content:space-between;gap:28px;margin-bottom:28px}.showcase-heading__copy{max-width:760px}
.showcase-heading h2{margin:9px 0 12px;color:var(--forest);font-size:clamp(29px,3.3vw,44px);line-height:1.08;letter-spacing:-1.5px;font-weight:900}.showcase-heading h2 span{color:var(--leaf)}
.showcase-heading p{max-width:720px;margin:0;color:var(--muted);font-size:16px;line-height:1.65}.showcase-disclaimer{margin-top:10px;color:#8a958d;font-size:11px;line-height:1.45}
.carousel-controls{display:flex;flex:none;gap:10px}.carousel-arrow{width:48px;height:48px;display:grid;place-items:center;border:1px solid #dfe9d9;border-radius:50%;background:#fff;color:var(--forest);cursor:pointer;box-shadow:0 7px 20px rgba(8,39,25,.08);transition:transform .2s ease,color .2s ease,background .2s ease,border-color .2s ease,opacity .2s ease}
.carousel-arrow svg{width:21px;height:21px;fill:none;stroke:currentColor;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}.carousel-arrow:hover:not(:disabled){transform:translateY(-2px);background:var(--lime);border-color:var(--lime)}.carousel-arrow:disabled{opacity:.35;cursor:default;box-shadow:none}
.carousel-track{display:flex;gap:18px;width:100%;overflow-x:auto;overflow-y:hidden;scroll-snap-type:x mandatory;scroll-behavior:smooth;scrollbar-width:none;overscroll-behavior-x:contain;cursor:grab;padding:4px 2px 18px;touch-action:pan-x pan-y}.carousel-track::-webkit-scrollbar{display:none}.carousel-track.is-dragging{cursor:grabbing;scroll-behavior:auto;user-select:none}.carousel-track img{-webkit-user-drag:none;user-select:none}
.portfolio-card{flex:0 0 calc((100% - 54px)/4);min-width:0;overflow:hidden;border:1px solid #e8eee5;border-radius:20px;background:#fff;box-shadow:0 12px 30px rgba(12,44,25,.07);scroll-snap-align:start;transition:transform .25s ease,box-shadow .25s ease}.portfolio-card:hover{transform:translateY(-4px);box-shadow:0 20px 42px rgba(12,44,25,.13)}
.portfolio-card__visual{position:relative;height:245px;overflow:hidden;background:#e8efe2}.portfolio-card__visual img{width:100%;height:100%;object-fit:cover;transition:transform .5s ease}.portfolio-card:hover .portfolio-card__visual img{transform:scale(1.045)}
.portfolio-card__tag{position:absolute;top:13px;left:13px;padding:8px 11px;border:1px solid rgba(255,255,255,.3);border-radius:999px;color:#fff;background:rgba(3,28,16,.72);backdrop-filter:blur(10px);font-size:10px;font-weight:850;letter-spacing:.04em}
.portfolio-card__body{min-height:137px;padding:20px 20px 22px}.portfolio-card__number{display:block;margin-bottom:8px;color:var(--leaf);font-size:11px;font-weight:900;letter-spacing:.12em}.portfolio-card h3{margin:0 0 8px;color:var(--forest);font-size:17px;line-height:1.22;font-weight:900}.portfolio-card p{margin:0;color:var(--muted);font-size:13px;line-height:1.5}
.showcase-footer{display:flex;align-items:center;justify-content:space-between;gap:20px;margin-top:18px}.showcase-footer>span{color:#829087;font-size:12px;line-height:1.5}
.btn--shine{position:relative;isolation:isolate;overflow:hidden}.btn--shine::before{content:"";position:absolute;z-index:0;top:-60%;bottom:-60%;left:-72%;width:43%;transform:skewX(-22deg);background:linear-gradient(90deg,transparent,rgba(255,255,255,.78),transparent);transition:left .65s ease;pointer-events:none}.btn--shine:hover::before{left:135%}.btn--shine>span,.btn--shine>svg{position:relative;z-index:1}.btn--shine:hover{box-shadow:0 13px 30px rgba(195,225,38,.34);transform:translateY(-2px)}
.review-track{padding-bottom:20px}.review-card{flex:0 0 calc((100% - 36px)/3);min-width:0;min-height:300px;padding:25px;border:1px solid #e6eee3;border-radius:22px;background:#fff;box-shadow:0 12px 30px rgba(12,44,25,.06);scroll-snap-align:start}
.review-card__top{display:flex;align-items:center;gap:14px}.review-avatar{flex:0 0 58px;width:58px;height:58px;display:grid;place-items:center;border:1px solid rgba(91,158,22,.24);border-radius:50%;color:#fff;background:radial-gradient(circle at 30% 25%,#8abf40,#174b2a 76%);box-shadow:0 6px 16px rgba(8,39,25,.14)}
.review-avatar svg{width:29px;height:29px;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round;stroke-linejoin:round}.review-card__person{display:grid;gap:4px}.review-card__person strong{color:var(--forest);font-size:14px;font-weight:900}.review-card__person span{color:#8a958d;font-size:10px}
.review-stars{margin:19px 0 10px;color:#c5a94f;font-size:25px;line-height:1;letter-spacing:3px}.review-card__topic{display:inline-flex;padding:6px 10px;border-radius:999px;color:#477a1a;background:#f0f7e7;font-size:10px;font-weight:850}.review-card>p{min-height:48px;margin:14px 0 11px;color:#526357;font-size:14px;line-height:1.55}.review-card__note{display:block;color:#9aa59d;font-size:10px;line-height:1.45}
.company-section{padding-top:82px;padding-bottom:84px}.company-card{display:grid;grid-template-columns:minmax(0,.94fr) minmax(0,1.06fr);overflow:hidden;border:1px solid #e6eee3;border-radius:28px;background:#fff;box-shadow:0 20px 55px rgba(8,39,25,.09)}
.company-visual{position:relative;min-height:460px;overflow:hidden;background:#0c2d1d}.company-visual>img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}.company-visual__shade{position:absolute;inset:0;background:linear-gradient(180deg,rgba(3,26,15,.05) 15%,rgba(3,26,15,.78) 100%),linear-gradient(90deg,rgba(3,26,15,.18),transparent 80%)}
.company-visual__caption{position:absolute;left:34px;right:34px;bottom:36px;display:grid;gap:10px;color:#fff}.company-visual__caption span{color:var(--lime);font-size:11px;font-weight:900;letter-spacing:.17em}.company-visual__caption strong{max-width:390px;font-size:clamp(25px,3vw,39px);line-height:1.08;letter-spacing:-1px}
.company-visual__seal{position:absolute;top:28px;right:28px;width:56px;height:56px;display:grid;place-items:center;border:1px solid rgba(255,255,255,.32);border-radius:50%;background:rgba(3,25,15,.48);backdrop-filter:blur(10px)}.company-visual__seal svg{width:34px;height:34px;fill:none;stroke:var(--lime);stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
.company-copy{display:flex;flex-direction:column;align-items:flex-start;justify-content:center;padding:clamp(30px,5vw,62px)}.company-copy h2{margin:10px 0 17px;color:var(--forest);font-size:clamp(29px,3.2vw,43px);line-height:1.08;letter-spacing:-1.4px;font-weight:900}.company-copy h2 span{color:var(--leaf)}.company-copy p{margin:0 0 14px;color:#637368;font-size:15px;line-height:1.7}
.company-points{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:13px 17px;margin:10px 0 27px}.company-points>div{display:flex;align-items:flex-start;gap:9px;color:#334d3c;font-size:12px;line-height:1.45;font-weight:750}.company-point-icon{flex:0 0 21px;width:21px;height:21px;display:grid;place-items:center;border-radius:50%;color:#fff;background:var(--leaf);font-size:12px;font-weight:900}.company-copy .btn{margin-top:2px}
.nav-services>summary{user-select:none}.nav-services:hover>.mega-menu,.nav-services[open]>.mega-menu{opacity:1;visibility:visible;pointer-events:auto;transform:translate(-50%,0)}
@media(max-width:1080px){.portfolio-card{flex-basis:calc((100% - 18px)/2)}.review-card{flex-basis:calc((100% - 18px)/2)}.company-visual{min-height:420px}}
@media(max-width:760px){.feature-points .feature-point{padding:11px 12px;font-size:12px}.showcase-section,.review-section,.company-section{padding-top:58px;padding-bottom:60px}.showcase-heading{align-items:flex-start;flex-direction:column;gap:18px;margin-bottom:20px}.carousel-controls{align-self:flex-end}.carousel-arrow{width:43px;height:43px}.portfolio-card__visual{height:220px}.portfolio-card__body{min-height:130px;padding:17px}.showcase-footer{align-items:flex-start;flex-direction:column}.showcase-footer .btn{width:auto}.review-card{min-height:286px;padding:20px}.company-card{grid-template-columns:1fr;border-radius:22px}.company-visual{min-height:340px}.company-copy{padding:29px 25px 32px}.company-copy p{font-size:14px}}
@media(max-width:560px){.portfolio-card,.review-card{flex-basis:88%}.company-visual{min-height:300px}.company-points{grid-template-columns:1fr}.showcase-heading p{font-size:14px}}
@media(prefers-reduced-motion:reduce){.service-card,.service-card::after,.btn--shine::before,.portfolio-card,.portfolio-card__visual img{animation:none!important;transition:none!important}.carousel-track{scroll-behavior:auto}}

</style>
  <script type="application/ld+json">
  {
    "@context": "https://schema.org",
    "@type": "Organization",
    "name": "Строй Гарант",
    "url": "https://stroy-garant1.ru/",
    "description": "Земляные работы и комплексное благоустройство участков: газон, дренаж, садовые дорожки и озеленение.",
    "knowsAbout": ["ландшафтный дизайн", "ландшафтные работы", "инженерные коммуникации", "озеленение", "благоустройство", "уборка и расчистка", "снос и демонтаж", "инженерный замер"]
  }
  </script>

  <style id="sg-logo-image-styles">
.brand{display:flex;align-items:center;gap:12px;min-width:245px;flex:none;text-decoration:none}
.brand-logo-frame{display:flex;align-items:center;justify-content:center;flex:0 0 58px;width:58px;height:58px;overflow:hidden;border-radius:13px;background:rgba(255,255,255,.96)}
.brand-logo-image{display:block;width:100%;height:100%;max-width:none;object-fit:contain;object-position:center}
.brand-copy{display:grid;align-content:center;gap:5px;min-width:0}
.brand-wordmark{display:block;font-size:clamp(20px,1.85vw,27px);font-weight:900;letter-spacing:-.045em;line-height:1;white-space:nowrap;background:linear-gradient(96deg,#080b09 0%,#15251a 58%,#628d2f 100%);background-clip:text;-webkit-background-clip:text;color:transparent;-webkit-text-fill-color:transparent;-webkit-text-stroke:0 transparent;text-shadow:none;filter:none}
.brand-subtitle{display:block;max-width:245px;color:#65756a;font-size:10px;font-weight:700;line-height:1.22;letter-spacing:.005em;white-space:normal}
.brand:hover .brand-wordmark{text-decoration:none}
.hero,.hero-inner{min-height:743px}
.benefit span:last-child{font-size:clamp(12px,.95vw,13px)!important;line-height:1.45}
.intro::before{left:0!important;width:100%!important;max-width:100%}
.portfolio-card,.portfolio-card:hover,.portfolio-card:focus-within,.review-card,.review-card:hover,.review-card:focus-within{box-shadow:none!important}
.portfolio-card{transition:transform .25s ease}
.nav-services>summary{width:46px;height:46px;min-width:46px;display:grid;place-items:center;padding:0;border:1px solid #dfe9d9;border-radius:13px;background:linear-gradient(145deg,#fff,#f8fbf4);color:var(--forest);cursor:pointer;list-style:none;box-shadow:0 5px 16px rgba(8,39,25,.07);transition:transform .2s ease,border-color .2s ease,background .2s ease}
.nav-services>summary::-webkit-details-marker{display:none}
.nav-services>summary::marker{content:""}
.nav-services>summary:hover,.nav-services[open]>summary{transform:translateY(-1px);border-color:#b4cf9c;background:#f4f9eb;color:var(--forest)}
.menu-burger{width:22px;display:grid;gap:5px}
.menu-burger span{display:block;width:22px;height:2px;border-radius:2px;background:#153b23;transition:transform .22s ease,opacity .18s ease}
.nav-services[open] .menu-burger span:nth-child(1){transform:translateY(7px) rotate(45deg)}
.nav-services[open] .menu-burger span:nth-child(2){opacity:0}
.nav-services[open] .menu-burger span:nth-child(3){transform:translateY(-7px) rotate(-45deg)}
.site-footer .brand-logo-frame{background:#fff}
.site-footer .brand-wordmark{background:linear-gradient(96deg,#fff 0%,#e5f0d1 62%,#b5df65 100%);background-clip:text;-webkit-background-clip:text;color:transparent;-webkit-text-fill-color:transparent;-webkit-text-stroke:0 transparent;text-shadow:none}
.site-footer .brand-subtitle{color:rgba(230,241,231,.78)}
.brand-logo-frame{filter:drop-shadow(0 3px 8px rgba(0,0,0,.12))}
@media(max-width:1180px){.brand{min-width:235px}.brand-subtitle{font-size:9.5px}}
@media(max-width:760px){
 .hero,.hero-inner{min-height:997px}
 .brand{min-width:0;gap:9px}
 .brand-logo-frame{width:50px;height:52px;flex-basis:50px}
 .brand-wordmark{font-size:21px}
 .brand-subtitle{max-width:195px;font-size:9px}
 .benefit span:last-child{font-size:12px!important}
}
@media(max-width:390px){
 .hero,.hero-inner{min-height:1082px}
 .brand-logo-frame{width:46px;height:48px;flex-basis:46px}
 .brand-wordmark{font-size:19px}
 .brand-subtitle{max-width:165px;font-size:8.5px}
}

/* Compact desktop header: keep brand, navigation and CTA inside the viewport */
@media (min-width:761px) and (max-width:1040px){
  .header-inner{gap:12px}
  .brand{min-width:0;flex:0 1 185px;gap:8px}
  .brand-logo-frame{width:50px;height:50px;flex-basis:50px}
  .brand-copy{flex:1;min-width:0}
  .brand-wordmark{font-size:18px}
  .brand-subtitle{max-width:130px;font-size:8px;line-height:1.2}
  .main-nav{min-width:0;flex:1 1 auto;gap:9px}
  .main-nav a{font-size:10px}
  .nav-services>summary{width:42px;height:42px;min-width:42px}
  .header-action{flex:0 0 auto;gap:0}
  .header-action .btn{min-height:44px;padding:0 11px;font-size:10px;gap:8px}
}

/* sg-footer-carousel-restoration */

/* Restored footer layout for the current footer markup */
.site-footer {
  padding: 46px 0 24px;
  background: linear-gradient(135deg, #061f14 0%, #0b2f1e 56%, #04170f 100%);
  color: rgba(255,255,255,.78);
}
.footer-grid {
  display: grid;
  grid-template-columns: minmax(0,1.3fr) repeat(3,minmax(0,1fr));
  gap: clamp(20px,2.7vw,40px);
  align-items: start;
}
.footer-brand-block { min-width: 0; max-width: 440px; }
.footer-brand-link {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  max-width: 100%;
  text-decoration: none;
}
.footer-brand-link .brand-copy { min-width: 0; }
.footer-tagline {
  max-width: 400px;
  margin: 18px 0 0;
  color: rgba(255,255,255,.82);
  font-size: 13px;
  line-height: 1.6;
}
.footer-note {
  max-width: 420px;
  margin: 12px 0 0;
  color: rgba(255,255,255,.5);
  font-size: 11px;
  line-height: 1.55;
}
.footer-col { min-width: 0; }
.footer-col h3 {
  margin: 0 0 16px;
  color: #fff;
  font-size: 14px;
  line-height: 1.35;
  font-weight: 850;
}
.footer-col ul {
  display: grid;
  gap: 10px;
  margin: 0;
  padding: 0;
  list-style: none;
}
.footer-col li { margin: 0; padding: 0; }
.footer-col a {
  display: inline-block;
  color: rgba(255,255,255,.7);
  font-size: 12px;
  line-height: 1.5;
  text-decoration: none;
  transition: color .2s ease, transform .2s ease;
}
.footer-col a:hover { color: var(--lime); transform: translateX(2px); }
.footer-col a:focus-visible,
.footer-bottom-links a:focus-visible,
.footer-brand-link:focus-visible {
  outline: 2px solid var(--lime);
  outline-offset: 3px;
  border-radius: 4px;
}
.footer-legal-tag {
  display: inline-flex;
  margin-top: 12px;
  padding: 5px 9px;
  border-radius: 999px;
  background: rgba(217,245,60,.11);
  color: var(--lime);
  font-size: 10px;
  font-weight: 750;
}
.footer-bottom {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  margin-top: 32px;
  padding-top: 18px;
  border-top: 1px solid rgba(255,255,255,.12);
  color: rgba(255,255,255,.52);
  font-size: 11px;
}
.footer-bottom p { margin: 0; font-size: inherit; color: inherit; }
.footer-bottom-links { display: flex; flex-wrap: wrap; gap: 10px 18px; }
.footer-bottom-links a {
  color: rgba(255,255,255,.62);
  font-size: 11px;
  line-height: 1.45;
  transition: color .2s ease;
}
.footer-bottom-links a:hover { color: var(--lime); }

/* Remove mandatory snapping only while the pointer is actively dragging.
   On release the existing script smoothly settles on the nearest card. */
.carousel-track.is-dragging {
  scroll-snap-type: none !important;
  scroll-behavior: auto !important;
  cursor: grabbing;
  user-select: none;
  -webkit-user-select: none;
}
.carousel-track.is-settling { scroll-behavior: smooth; }

@media (max-width: 1180px) {
  .footer-grid { grid-template-columns: repeat(2,minmax(0,1fr)); gap: 30px 26px; }
  .footer-brand-block { grid-column: 1 / -1; max-width: 680px; }
}
@media (max-width: 760px) {
  .site-footer { padding: 38px 0 22px; }
  .footer-grid { grid-template-columns: repeat(2,minmax(0,1fr)); gap: 26px 18px; }
  .footer-brand-block { grid-column: 1 / -1; }
  .footer-bottom { align-items: flex-start; flex-direction: column; gap: 12px; }
}
@media (max-width: 480px) {
  .footer-grid { grid-template-columns: minmax(0,1fr); gap: 24px; }
  .footer-brand-block { grid-column: auto; }
  .footer-col ul { gap: 9px; }
}



/* sg-avatar-footer-visual-v2 */

/* sg-avatar-footer-visual-v2 — circular review portraits and premium footer */
.review-avatar {
  position: relative !important;
  display: block !important;
  flex: 0 0 58px !important;
  width: 58px !important;
  height: 58px !important;
  min-width: 58px !important;
  min-height: 58px !important;
  aspect-ratio: 1 / 1;
  box-sizing: border-box;
  overflow: hidden !important;
  border-radius: 50% !important;
  isolation: isolate;
  background: radial-gradient(circle at 30% 25%, #8abf40, #174b2a 76%);
  box-shadow: 0 7px 18px rgba(8,39,25,.16), 0 0 0 1px rgba(190,242,100,.18);
}
.review-avatar img {
  display: block !important;
  width: 100% !important;
  height: 100% !important;
  min-width: 100% !important;
  min-height: 100% !important;
  max-width: none !important;
  object-fit: cover !important;
  object-position: 50% 50% !important;
  border-radius: inherit !important;
}
.review-avatar::after {
  content: "";
  position: absolute;
  inset: 0;
  border: 1px solid rgba(235,249,217,.72);
  border-radius: inherit;
  box-shadow: inset 0 0 0 2px rgba(6,31,20,.08);
  pointer-events: none;
}

/* Deep emerald layers, soft light fields and subtle topographic SVG linework */
.site-footer {
  position: relative;
  isolation: isolate;
  overflow: hidden;
  border-top: 1px solid rgba(209,241,172,.17);
  background:
    radial-gradient(ellipse 52rem 26rem at 5% -4%, rgba(166,230,92,.19), transparent 68%),
    radial-gradient(ellipse 43rem 29rem at 96% 18%, rgba(36,180,132,.19), transparent 68%),
    radial-gradient(ellipse 46rem 22rem at 57% 112%, rgba(20,105,91,.25), transparent 70%),
    linear-gradient(132deg, #04150f 0%, #082b20 46%, #071b24 100%);
  box-shadow: inset 0 1px 0 rgba(255,255,255,.035);
}
.site-footer::before {
  content: "";
  position: absolute;
  inset: 0;
  z-index: -1;
  pointer-events: none;
  background-image:
    linear-gradient(90deg, rgba(4,21,15,.72) 0%, rgba(4,21,15,.12) 48%, rgba(4,21,15,.04) 100%),
    url("data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAxMjAwIDgwMCIgZmlsbD0ibm9uZSI+CjxkZWZzPgogIDxwYXR0ZXJuIGlkPSJ0b3BvIiB3aWR0aD0iMzEwIiBoZWlnaHQ9IjI1MCIgcGF0dGVyblVuaXRzPSJ1c2VyU3BhY2VPblVzZSI+CiAgICA8cGF0aCBkPSJNLTMwIDE3MEMzNSAxMDUgOTMgOTggMTUxIDEzMHM5NSA0NSAxNTAtNU0tNTAgMjA1YzcxLTcwIDEzMy04OCAyMDItNDhzMTEwIDM4IDE2NS0xNU0tMjUgMjM4YzgwLTY2IDE0MS05MiAyMDYtNTJzMTExIDM3IDE2MS0xMCIgc3Ryb2tlPSIjQjdFNzdCIiBzdHJva2Utd2lkdGg9IjEiIHN0cm9rZS1vcGFjaXR5PSIuMTgiLz4KICA8L3BhdHRlcm4+CiAgPGxpbmVhckdyYWRpZW50IGlkPSJsaW5lIiB4MT0iMCIgeTE9IjAiIHgyPSIxIiB5Mj0iMSI+CiAgICA8c3RvcCBzdG9wLWNvbG9yPSIjRDlGOTlEIiBzdG9wLW9wYWNpdHk9Ii40NSIvPgogICAgPHN0b3Agb2Zmc2V0PSIxIiBzdG9wLWNvbG9yPSIjMzREMzk5IiBzdG9wLW9wYWNpdHk9Ii4wNCIvPgogIDwvbGluZWFyR3JhZGllbnQ+CjwvZGVmcz4KPHJlY3Qgd2lkdGg9IjEyMDAiIGhlaWdodD0iODAwIiBmaWxsPSJ1cmwoI3RvcG8pIi8+CjxnIHN0cm9rZT0idXJsKCNsaW5lKSIgc3Ryb2tlLXdpZHRoPSIxLjM1Ij4KICA8cGF0aCBkPSJNNjIwLTkwQzc2MCAzMCAxMDEwLTEwIDExMDAgMTIwcy0zNiAyMTAgNjYgMzAyIDc0IDI2MCAxOTUgMzUxIi8+CiAgPHBhdGggZD0iTTU3NS02NUM3MzAgNzAgOTcwIDMwIDEwNTUgMTUwcy0zMSAyMDIgNzAgMjk2IDc1IDI1MCAxOTAgMzI2Ii8+CiAgPHBhdGggZD0iTTUzMC0zNUM3MDAgMTEwIDkyNSA3NCAxMDEwIDE4NHMtMjIgMTkzIDc0IDI4OCA3NCAyMzYgMTgzIDMwMSIvPgogIDxwYXRoIGQ9Ik00ODUtNUM2NjUgMTUwIDg4MCAxMTggOTY1IDIxOHMtMTMgMTg1IDc4IDI3OSA3MiAyMjAgMTc2IDI3NiIvPgogIDxwYXRoIGQ9Ik0tODAgNjIwQzEzMCA1MTAgMjQwIDU3MCAzNTIgNjUwczI1MCA2MiAzNTAtMTYiLz4KICA8cGF0aCBkPSJNLTkwIDY3MEMxMjAgNTYwIDI0MCA2MTUgMzUwIDcwMHMyNDUgNTUgMzQ1LTI1Ii8+CiAgPHBhdGggZD0iTS0xMDAgNzIwQzExNSA2MTAgMjMwIDY3MCAzNDIgNzQ4czIzOCA1MSAzMzQtMjYiLz4KPC9nPgo8ZyBmaWxsPSIjQkVGMjY0IiBmaWxsLW9wYWNpdHk9Ii4xNiI+CiAgPGNpcmNsZSBjeD0iMTAyMCIgY3k9IjEyNSIgcj0iMyIvPjxjaXJjbGUgY3g9IjEwNjciIGN5PSIxNzUiIHI9IjIiLz4KICA8Y2lyY2xlIGN4PSI5MzAiIGN5PSIyMjgiIHI9IjIuNSIvPjxjaXJjbGUgY3g9IjI3MCIgY3k9IjYxMCIgcj0iMyIvPgo8L2c+Cjwvc3ZnPg==");
  background-repeat: no-repeat;
  background-position: center, right 7% center;
  background-size: cover, min(1120px, 100%) auto;
  opacity: .76;
  mix-blend-mode: screen;
}
.site-footer::after {
  content: "";
  position: absolute;
  z-index: -1;
  right: -305px;
  bottom: -525px;
  width: 690px;
  height: 690px;
  border: 1px solid rgba(190,242,100,.19);
  border-radius: 50%;
  background: radial-gradient(circle, rgba(74,222,128,.10) 0%, rgba(74,222,128,.025) 46%, transparent 70%);
  box-shadow:
    0 0 0 34px rgba(190,242,100,.035),
    0 0 0 82px rgba(190,242,100,.027),
    0 0 0 142px rgba(190,242,100,.018);
  pointer-events: none;
}
.site-footer > .wrap {
  position: relative;
  z-index: 1;
}
.site-footer .footer-grid {
  grid-template-columns: minmax(0,1.3fr) repeat(3,minmax(0,1fr));
  gap: clamp(22px,2.7vw,42px);
  align-items: start;
}
.site-footer .footer-brand-block { max-width: 460px; }
.site-footer .footer-brand-link {
  transition: transform .28s ease, filter .28s ease;
}
.site-footer .footer-brand-link:hover {
  transform: translateY(-2px);
  filter: drop-shadow(0 8px 18px rgba(163,230,53,.13));
}
.site-footer .brand-logo-frame {
  border: 1px solid rgba(205,235,174,.28);
  box-shadow: 0 8px 28px rgba(0,0,0,.18), 0 0 0 4px rgba(255,255,255,.035);
}
.site-footer .footer-tagline {
  color: rgba(245,255,239,.86);
  line-height: 1.65;
}
.site-footer .footer-note {
  padding: 11px 13px;
  border-left: 2px solid rgba(190,242,100,.55);
  border-radius: 0 11px 11px 0;
  background: linear-gradient(100deg, rgba(255,255,255,.065), rgba(255,255,255,.018));
  color: rgba(226,241,225,.58);
  line-height: 1.6;
  backdrop-filter: blur(7px);
}
.site-footer .footer-col { min-width: 0; }
.site-footer .footer-col h3 {
  position: relative;
  margin-bottom: 17px;
  padding-bottom: 12px;
  color: #f5ffe9;
  letter-spacing: .015em;
  text-shadow: 0 2px 14px rgba(0,0,0,.22);
}
.site-footer .footer-col h3::after {
  content: "";
  position: absolute;
  left: 0;
  bottom: 0;
  width: 42px;
  height: 2px;
  border-radius: 99px;
  background: linear-gradient(90deg, #d9f99d 0%, #65a30d 68%, rgba(101,163,13,0) 100%);
  box-shadow: 0 0 13px rgba(190,242,100,.38);
}
.site-footer .footer-col ul { gap: 10px; }
.site-footer .footer-col a {
  position: relative;
  display: inline-flex;
  align-items: flex-start;
  max-width: 100%;
  padding: 2px 0 6px;
  color: rgba(235,247,233,.73);
  line-height: 1.52;
  text-decoration: none;
  transition: color .25s ease, transform .25s ease, text-shadow .25s ease;
}
.site-footer .footer-col a::before {
  content: "";
  position: absolute;
  left: -12px;
  top: .78em;
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #bef264;
  box-shadow: 0 0 0 3px rgba(190,242,100,.10), 0 0 12px rgba(190,242,100,.72);
  opacity: 0;
  transform: translateX(-5px) scale(.5);
  transition: opacity .24s ease, transform .24s ease;
}
.site-footer .footer-col a::after {
  content: "";
  position: absolute;
  left: 0;
  right: 0;
  bottom: 1px;
  height: 1px;
  border-radius: 99px;
  background: linear-gradient(90deg, #d9f99d 0%, #65a30d 62%, rgba(101,163,13,0) 100%);
  box-shadow: 0 0 10px rgba(190,242,100,.32);
  transform: scaleX(0);
  transform-origin: left center;
  transition: transform .3s cubic-bezier(.2,.8,.2,1);
}
.site-footer .footer-col a:hover,
.site-footer .footer-col a:focus-visible {
  color: #fbfff5;
  transform: translateX(5px);
  text-shadow: 0 0 18px rgba(190,242,100,.18);
}
.site-footer .footer-col a:hover::before,
.site-footer .footer-col a:focus-visible::before {
  opacity: 1;
  transform: translateX(0) scale(1);
}
.site-footer .footer-col a:hover::after,
.site-footer .footer-col a:focus-visible::after {
  transform: scaleX(1);
}
.site-footer .footer-legal-tag {
  border: 1px solid rgba(190,242,100,.21);
  background: linear-gradient(115deg, rgba(190,242,100,.14), rgba(16,185,129,.08));
  box-shadow: inset 0 1px 0 rgba(255,255,255,.06);
  backdrop-filter: blur(8px);
}
.site-footer .footer-bottom {
  border-top-color: rgba(205,235,174,.16);
  color: rgba(220,237,221,.55);
}
.site-footer .footer-bottom-links { gap: 11px 20px; }
.site-footer .footer-bottom-links a {
  position: relative;
  display: inline-block;
  padding-bottom: 4px;
  color: rgba(228,242,226,.69);
  transition: color .24s ease, transform .24s ease;
}
.site-footer .footer-bottom-links a::after {
  content: "";
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 1px;
  background: linear-gradient(90deg, #bef264, rgba(74,222,128,0));
  transform: scaleX(0);
  transform-origin: left center;
  transition: transform .28s ease;
}
.site-footer .footer-bottom-links a:hover,
.site-footer .footer-bottom-links a:focus-visible {
  color: #fff;
  transform: translateY(-1px);
}
.site-footer .footer-bottom-links a:hover::after,
.site-footer .footer-bottom-links a:focus-visible::after {
  transform: scaleX(1);
}
.site-footer .footer-col a:focus-visible,
.site-footer .footer-bottom-links a:focus-visible,
.site-footer .footer-brand-link:focus-visible {
  outline: 2px solid #bef264;
  outline-offset: 4px;
  border-radius: 4px;
}
@media (max-width: 1180px) {
  .site-footer .footer-grid {
    grid-template-columns: repeat(2,minmax(0,1fr));
    gap: 30px 26px;
  }
  .site-footer .footer-brand-block { grid-column: 1 / -1; max-width: 700px; }
}
@media (max-width: 760px) {
  .site-footer { padding-top: 40px; }
  .site-footer .footer-grid { grid-template-columns: repeat(2,minmax(0,1fr)); gap: 26px 18px; }
  .site-footer .footer-brand-block { grid-column: 1 / -1; }
  .site-footer .footer-bottom { align-items: flex-start; flex-direction: column; gap: 13px; }
  .site-footer::before { background-position: center, right -210px center; background-size: cover, 760px auto; opacity: .36; }
}
@media (max-width: 480px) {
  .site-footer .footer-grid { grid-template-columns: minmax(0,1fr); gap: 24px; }
  .site-footer .footer-brand-block { grid-column: auto; }
  .site-footer::after { right: -430px; bottom: -510px; opacity: .7; }
}
@media (prefers-reduced-motion: reduce) {
  .site-footer .footer-brand-link,
  .site-footer .footer-col a,
  .site-footer .footer-col a::before,
  .site-footer .footer-col a::after,
  .site-footer .footer-bottom-links a,
  .site-footer .footer-bottom-links a::after {
    transition: none !important;
  }
}

</style>
<style id="sg-contact-experience-styles">

/* sg-contact-experience-v1: right contact drawer + accessible callback dialog */
.sg-contact-trigger {
  appearance: none;
  border: 0;
  padding: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}
.sg-contact-trigger strong { transition: color .2s ease; }
.sg-contact-trigger:hover strong,
.sg-contact-trigger:focus-visible strong { color: var(--leaf); }
.sg-contact-trigger:focus-visible { outline: 2px solid var(--leaf); outline-offset: 6px; border-radius: 8px; }
.sg-contact-trigger .sg-contact-hint { display:block; margin-top:3px; color:var(--muted); font-size:10px; font-weight:600; }
.sg-contact-backdrop {
  position: fixed; inset: 0; z-index: 1000;
  background: rgba(3, 19, 11, .58);
  -webkit-backdrop-filter: blur(7px); backdrop-filter: blur(7px);
  opacity: 0; visibility: hidden; pointer-events: none;
  transition: opacity .28s ease, visibility .28s ease;
}
.sg-contact-backdrop.is-visible { opacity:1; visibility:visible; pointer-events:auto; }
body.sg-drawer-open { overflow:hidden; }
.sg-contact-drawer {
  position:fixed; z-index:1001; top:0; right:0; bottom:0;
  width:min(470px,94vw); max-width:100%;
  display:flex; flex-direction:column; overflow:hidden;
  color:#183325;
  background:linear-gradient(160deg,#fff 0%,#f4f8ef 100%);
  border-radius:24px 0 0 24px;
  box-shadow:0 28px 90px rgba(0,20,10,.34);
  transform:translateX(105%); visibility:hidden; pointer-events:none;
  transition:transform .36s cubic-bezier(.2,.78,.2,1),visibility .36s ease;
}
.sg-contact-drawer.is-open { transform:translateX(0); visibility:visible; pointer-events:auto; }
.sg-drawer-hero {
  position:relative; flex:none; overflow:hidden;
  padding:27px 30px 25px; color:#fff;
  background:
    radial-gradient(circle at 93% 5%,rgba(190,242,100,.25),transparent 32%),
    radial-gradient(circle at 8% 100%,rgba(52,211,153,.22),transparent 38%),
    linear-gradient(145deg,#0d492b 0%,#062819 74%,#0a3326 100%);
}
.sg-drawer-hero::after {
  content:""; position:absolute; width:230px; height:230px; right:-120px; bottom:-160px;
  border:1px solid rgba(255,255,255,.19); border-radius:50%;
  box-shadow:0 0 0 26px rgba(255,255,255,.035),0 0 0 54px rgba(255,255,255,.025);
  pointer-events:none;
}
.sg-drawer-brandline { display:flex; align-items:center; gap:9px; color:rgba(255,255,255,.78); font-size:9px; font-weight:900; letter-spacing:.16em; }
.sg-drawer-branddot { width:8px; height:8px; border-radius:50%; background:#d9f53c; box-shadow:0 0 0 4px rgba(217,245,60,.16); }
.sg-drawer-eyebrow { display:block; margin-top:24px; color:#d9f53c; font-size:10px; font-weight:900; letter-spacing:.18em; }
.sg-drawer-hero h2 { position:relative; z-index:1; margin:9px 45px 8px 0; color:#fff; font-size:clamp(25px,3vw,33px); line-height:1.04; letter-spacing:-.03em; }
.sg-drawer-hero p { position:relative; z-index:1; max-width:350px; margin:0; color:rgba(255,255,255,.8); font-size:13px; line-height:1.5; }
.sg-drawer-close {
  position:absolute; z-index:4; top:18px; right:19px; width:42px; height:42px;
  display:grid; place-items:center; border:1px solid rgba(255,255,255,.3); border-radius:50%;
  color:#fff; background:rgba(255,255,255,.12); cursor:pointer;
  transition:transform .2s ease,background .2s ease,border-color .2s ease;
}
.sg-drawer-close:hover { transform:rotate(90deg); background:rgba(255,255,255,.22); border-color:rgba(255,255,255,.65); }
.sg-drawer-close svg { width:20px; height:20px; fill:none; stroke:currentColor; stroke-width:2; stroke-linecap:round; }
.sg-drawer-content { flex:1; min-height:0; overflow:auto; overscroll-behavior:contain; padding:22px 25px 26px; }
.sg-drawer-section { margin:0 0 22px; }
.sg-drawer-kicker { display:block; margin-bottom:11px; color:#718276; font-size:9px; font-weight:900; letter-spacing:.16em; }
.sg-drawer-phone {
  display:flex; align-items:center; gap:12px; min-height:68px; margin:0 0 9px; padding:11px 13px;
  border:1px solid #e1ead9; border-radius:15px; background:rgba(255,255,255,.9);
  color:#173b26; box-shadow:0 5px 16px rgba(15,55,27,.035);
  transition:transform .22s ease,border-color .22s ease,box-shadow .22s ease;
}
.sg-drawer-phone:hover { transform:translateY(-2px); border-color:#a9ca8d; box-shadow:0 10px 24px rgba(15,55,27,.09); }
.sg-drawer-icon {
  width:40px; height:40px; flex:none; display:grid; place-items:center; border-radius:13px;
  color:#477d24; background:linear-gradient(145deg,#eff8e6,#e2f0d2);
}
.sg-drawer-icon svg { width:20px; height:20px; fill:none; stroke:currentColor; stroke-width:1.8; stroke-linecap:round; stroke-linejoin:round; }
.sg-drawer-phone small,.sg-drawer-email small { display:block; margin-bottom:4px; color:#849287; font-size:10px; font-weight:700; }
.sg-drawer-phone strong { display:block; color:#143a23; font-size:17px; line-height:1.2; letter-spacing:-.02em; }
.sg-drawer-arrow { width:17px; height:17px; margin-left:auto; color:#8ca77a; flex:none; }
.sg-drawer-arrow path { fill:none; stroke:currentColor; stroke-width:2; stroke-linecap:round; stroke-linejoin:round; }
.sg-drawer-email {
  display:flex; align-items:center; gap:12px; min-height:62px; padding:11px 13px;
  border:1px solid #e1ead9; border-radius:15px; background:rgba(255,255,255,.9); color:#173b26;
  transition:transform .22s ease,border-color .22s ease;
}
.sg-drawer-email:hover { transform:translateY(-2px); border-color:#a9ca8d; }
.sg-drawer-email strong { display:block; overflow-wrap:anywhere; color:#276b28; font-size:14px; }
.sg-drawer-socials { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:9px; }
.sg-drawer-social {
  min-height:77px; display:flex; flex-direction:column; align-items:center; justify-content:center; gap:7px;
  padding:10px 5px; border:1px solid #e0ead9; border-radius:14px; background:#fff;
  color:#526a58; font-size:10px; font-weight:800;
  transition:transform .2s ease,border-color .2s ease,box-shadow .2s ease;
}
.sg-drawer-social:hover { transform:translateY(-3px); border-color:#b4d69a; box-shadow:0 9px 20px rgba(20,65,31,.08); }
.sg-drawer-social svg { width:25px; height:25px; }
.sg-drawer-social .sg-wa { color:#20a75a; }
.sg-drawer-social .sg-max { color:#6954e8; }
.sg-drawer-social .sg-vk { color:#1687ef; }
.sg-drawer-social .sg-tg { color:#269bd6; }
.sg-requisites {
  margin:2px 0 18px; padding:15px 16px; border:1px solid rgba(116,151,91,.2);
  border-radius:15px; background:linear-gradient(120deg,rgba(239,248,230,.9),rgba(255,255,255,.9));
}
.sg-requisites strong { display:block; margin-bottom:8px; color:#315d2b; font-size:11px; }
.sg-requisites p { margin:0; color:#68796c; font-size:10px; line-height:1.65; }
.sg-drawer-callback {
  width:100%; min-height:50px; border:0; border-radius:999px; cursor:pointer;
  background:linear-gradient(110deg,#d9f53c,#c5e82a); color:#193019;
  font:inherit; font-size:13px; font-weight:900;
  box-shadow:0 9px 22px rgba(174,209,38,.22);
  transition:transform .2s ease,box-shadow .2s ease,filter .2s ease;
}
.sg-drawer-callback:hover { transform:translateY(-2px); box-shadow:0 13px 27px rgba(174,209,38,.3); filter:saturate(1.08); }
.sg-drawer-footnote { margin:12px 0 0; color:#849187; font-size:10px; line-height:1.5; text-align:center; }
.sg-contact-modal {
  width:min(92vw,540px); max-width:none; max-height:92vh; padding:0; border:1px solid rgba(255,255,255,.9);
  border-radius:25px; color:#183325; background:transparent; box-shadow:0 28px 90px rgba(0,20,10,.35); overflow:visible;
}
.sg-contact-modal::backdrop { background:rgba(3,19,11,.62); -webkit-backdrop-filter:blur(8px); backdrop-filter:blur(8px); }
.sg-modal-card { position:relative; max-height:92vh; overflow-y:auto; padding:clamp(25px,4vw,38px); border-radius:25px; background:linear-gradient(150deg,#fff,#f3f8ee); }
.sg-modal-close {
  position:absolute; top:13px; right:15px; width:38px; height:38px; display:grid; place-items:center;
  border:1px solid #dfe9d7; border-radius:50%; background:#fff; color:#315e2d; font-size:25px; line-height:1; cursor:pointer;
  transition:transform .2s ease,background .2s ease;
}
.sg-modal-close:hover { transform:rotate(90deg); background:#edf6e6; }
.sg-modal-kicker { color:#5b941f; font-size:10px; font-weight:900; letter-spacing:.17em; }
.sg-contact-modal h2 { margin:12px 42px 8px 0; color:#12351f; font-size:clamp(24px,3.5vw,32px); line-height:1.08; letter-spacing:-.025em; }
.sg-modal-description { margin:0 0 20px; color:#708073; font-size:13px; line-height:1.55; }
.sg-callback-form { display:grid; gap:13px; }
.sg-callback-form label { display:grid; gap:7px; color:#31523a; font-size:12px; font-weight:850; }
.sg-callback-form input[type="text"],.sg-callback-form input[type="tel"] {
  width:100%; min-height:49px; padding:0 14px; border:1px solid #dce8d5; border-radius:12px; outline:none;
  background:#fff; color:#193a25; font:inherit; font-size:14px; transition:border-color .2s ease,box-shadow .2s ease;
}
.sg-callback-form input:focus { border-color:#79ae3c; box-shadow:0 0 0 3px rgba(121,174,60,.13); }
.sg-consent { display:flex!important; grid-template-columns:18px 1fr; align-items:flex-start; gap:9px!important; color:#718073!important; font-size:10px!important; line-height:1.55; font-weight:600!important; }
.sg-consent input { width:16px; height:16px; margin:1px 0 0; accent-color:#5b941f; flex:none; }
.sg-consent a { color:#4e8522; text-decoration:underline; text-underline-offset:2px; }
.sg-modal-submit { width:100%; min-height:50px; border:0; border-radius:999px; background:linear-gradient(110deg,#d9f53c,#c5e82a); color:#193019; font:inherit; font-size:13px; font-weight:900; cursor:pointer; box-shadow:0 9px 22px rgba(174,209,38,.2); }
.sg-modal-submit:disabled { opacity:.62; cursor:wait; }
.sg-form-status { margin:0; padding:12px 14px; border:1px solid #e5e9d8; border-radius:12px; background:#f7faef; color:#536b50; font-size:12px; line-height:1.5; }
.sg-form-status[data-state="success"] { border-color:#b9dca0; background:#eff8e9; color:#285f2a; }
.sg-form-status[data-state="error"] { border-color:#edc1b9; background:#fff3f0; color:#a13b2e; }
.sg-form-honeypot { position:absolute!important; left:-10000px!important; top:auto!important; width:1px!important; height:1px!important; overflow:hidden!important; }
@media (max-width:1180px) {
  .header-action .sg-contact-trigger { display:flex!important; }
}
@media (max-width:1040px) {
  .header-action > .btn { display:none; }
  .header-action { gap:8px; }
  .sg-contact-trigger .sg-contact-hint { display:none; }
}
@media (max-width:760px) {
  .header-action .sg-contact-trigger { display:flex!important; }
  .sg-contact-trigger strong { font-size:11px!important; white-space:nowrap; }
  .sg-contact-trigger svg { width:19px!important; height:19px!important; }
  .sg-drawer-hero { padding:24px 22px 22px; }
  .sg-drawer-content { padding:18px 17px 22px; }
  .sg-contact-drawer { width:min(470px,96vw); border-radius:19px 0 0 19px; }
  .sg-drawer-phone strong { font-size:16px; }
}
@media (prefers-reduced-motion:reduce) {
  .sg-contact-backdrop,.sg-contact-drawer,.sg-drawer-phone,.sg-drawer-email,.sg-drawer-social,
  .sg-drawer-close,.sg-drawer-callback,.sg-modal-close { transition:none!important; }
}



/* 2026-12-06: modern, readable mega-menu and site-palette scrollbar */
.mega-menu {
  z-index: 60;
  width: min(1400px, calc(100vw - 40px));
  max-height: min(78vh, 720px);
  overflow-x: hidden;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-width: thin;
  scrollbar-color: #5b9e16 #edf4e8;
  scrollbar-gutter: stable;
  padding: 0 24px 20px;
}
.mega-menu::-webkit-scrollbar { width: 9px; }
.mega-menu::-webkit-scrollbar-track {
  margin-block: 10px;
  border-radius: 20px;
  background: #edf4e8;
}
.mega-menu::-webkit-scrollbar-thumb {
  border: 2px solid #edf4e8;
  border-radius: 20px;
  background: linear-gradient(180deg, #78b51b, #082719);
}
.mega-menu::-webkit-scrollbar-thumb:hover { background: #5b9e16; }
.mega-menu__top {
  position: sticky;
  top: 0;
  z-index: 8;
  margin: 0 -24px 18px;
  padding: 20px 26px;
  border-radius: 0 0 18px 18px;
  box-shadow: 0 10px 24px rgba(8, 39, 25, .14);
}
.mega-menu__grid {
  grid-template-columns: repeat(4, minmax(0, 1fr));
  align-items: stretch;
  gap: 14px;
}
.mega-menu__column { gap: 14px; }
.mega-category {
  min-width: 0;
  padding: 14px;
  border: 1px solid #e6eee2;
  border-bottom: 1px solid #e6eee2;
  border-radius: 16px;
  background: linear-gradient(180deg, #fff 0%, #fbfdf8 100%);
  box-shadow: 0 8px 22px rgba(8, 39, 25, .045);
  transition: border-color .2s ease, box-shadow .2s ease, transform .2s ease;
}
.mega-category:hover {
  border-color: #d3e6c3;
  box-shadow: 0 12px 26px rgba(8, 39, 25, .08);
  transform: translateY(-1px);
}
.mega-category:last-child { border-bottom: 1px solid #e6eee2; }
.mega-category h3 {
  align-items: center;
  gap: 9px;
  margin: 0 0 11px;
  font-size: 13px;
  line-height: 1.35;
  letter-spacing: -.01em;
}
.mega-category h3::before {
  width: 8px;
  height: 8px;
  margin-top: 0;
  box-shadow: 0 0 0 4px #eff6e9;
}
.mega-category h3 a {
  min-width: 0;
  overflow-wrap: anywhere;
}
.mega-subgroup {
  min-width: 0;
  margin-top: 11px;
  padding-top: 10px;
  border-top: 1px solid #edf2e8;
}
.mega-subgroup h4 {
  margin: 0 0 7px;
  color: #5b8f2a;
  font-size: 10px;
  line-height: 1.35;
  font-weight: 850;
  letter-spacing: .035em;
  text-transform: none;
  overflow-wrap: anywhere;
}
.mega-subgroup h4 a { color: inherit; }
.mega-subgroup ul { gap: 3px; margin: 0; padding: 0; }
.mega-subgroup li { min-width: 0; }
.mega-subgroup li a {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  min-width: 0;
  padding: 6px 8px;
  border-radius: 9px;
  color: #506257;
  font-size: 11px;
  line-height: 1.42;
  font-weight: 600;
  white-space: normal;
  overflow-wrap: anywhere;
  word-break: normal;
  hyphens: auto;
  transition: color .16s ease, background .16s ease, transform .16s ease;
}
.mega-subgroup li a::before {
  content: "";
  flex: 0 0 5px;
  width: 5px;
  height: 5px;
  margin-top: 6px;
  border-radius: 50%;
  background: #c9ddb9;
}
.mega-subgroup li a::after { content: none; }
.mega-subgroup li a svg.sg-menu-link-icon {
  flex: 0 0 12px;
  width: 12px;
  height: 12px;
  margin: 2px 0 0 auto;
  opacity: .48;
  color: #5b9e16;
}
.mega-subgroup li a:hover {
  color: #174b2a;
  background: #f0f7e9;
  transform: translateX(2px);
}
.mega-subgroup li a:hover::before { background: #5b9e16; }
.mega-menu__bottom {
  position: relative;
  margin-top: 16px;
  padding: 13px 15px;
  border: 1px solid #e3eddc;
  border-radius: 14px;
  background: linear-gradient(100deg, #f3f8ec, #fff);
  font-size: 11px;
}
@media (max-width: 1180px) {
  .mega-menu { width: min(1120px, calc(100vw - 28px)); }
  .mega-menu__grid { grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
}
@media (max-width: 760px) {
  .mega-menu {
    width: calc(100vw - 28px);
    max-height: 72vh;
    padding: 0 14px 14px;
  }
  .mega-menu__top { margin: 0 -14px 14px; padding: 16px 17px; }
  .mega-menu__grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
  .mega-menu__column { gap: 12px; }
  .mega-category { padding: 12px; }
  .mega-category h3 { font-size: 12px; }
  .mega-subgroup li a { font-size: 10.5px; }
}
@media (max-width: 520px) {
  .mega-menu { width: calc(100vw - 16px); max-height: 68vh; padding: 0 10px 12px; }
  .mega-menu__top { margin: 0 -10px 12px; padding: 15px 13px; }
  .mega-menu__grid { grid-template-columns: 1fr; gap: 10px; }
  .mega-menu__column { gap: 10px; }
  .mega-category { padding: 12px 13px; }
}


/* SG_TWO_COLUMN_MASONRY_MEGA_MENU_2026_12_06 */
.mega-menu { width: min(1360px, calc(100vw - 36px)); }
.mega-menu__layout {
  display: grid;
  grid-template-columns: minmax(230px, 270px) minmax(0, 1fr);
  gap: 22px;
  align-items: stretch;
  min-width: 0;
  padding: 2px 0 8px;
}
.mega-menu__sidebar {
  display: grid;
  align-content: start;
  gap: 9px;
  min-width: 0;
  padding: 4px 15px 8px 0;
  border-right: 1px solid #e5eee0;
}
.mega-menu__category {
  appearance: none;
  display: grid;
  grid-template-columns: 38px minmax(0, 1fr) 22px;
  align-items: center;
  gap: 10px;
  width: 100%;
  min-height: 58px;
  margin: 0;
  padding: 10px 11px;
  border: 1px solid #e5eee0;
  border-radius: 14px;
  background: linear-gradient(135deg, #fff 0%, #f9fcf6 100%);
  color: #173c26;
  text-align: left;
  font: inherit;
  font-size: 12px;
  font-weight: 850;
  line-height: 1.28;
  cursor: pointer;
  box-shadow: 0 5px 16px rgba(8,39,25,.045);
  transition: color .2s ease, background .2s ease, border-color .2s ease,
              box-shadow .2s ease, transform .2s ease;
}
.mega-menu__category:hover,
.mega-menu__category.is-active,
.mega-menu__category:focus-visible {
  border-color: #9dc66b;
  outline: none;
  color: #10321f;
  background: linear-gradient(110deg, #edf7e2 0%, #f7fbef 66%, #f0f8d7 100%);
  box-shadow: 0 10px 25px rgba(40,91,31,.13);
  transform: translateX(3px);
}
.mega-menu__category-icon {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border-radius: 11px;
  background: #edf5e6;
  color: #3c7c25;
  transition: color .2s ease, background .2s ease, transform .2s ease;
}
.mega-menu__category-icon svg {
  width: 19px;
  height: 19px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.65;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.mega-menu__category:hover .mega-menu__category-icon,
.mega-menu__category.is-active .mega-menu__category-icon {
  color: #fff;
  background: #245c2d;
  transform: scale(1.05);
}
.mega-menu__category-arrow,
.mega-menu__subcategory-arrow {
  display: grid;
  place-items: center;
  color: #7d9d6c;
  transition: color .2s ease, transform .2s ease;
}
.mega-menu__arrow { width: 17px; height: 17px; }
.mega-menu__category:hover .mega-menu__category-arrow,
.mega-menu__category.is-active .mega-menu__category-arrow {
  color: #397c23;
  transform: translateX(3px);
}
.mega-menu__content { min-width: 0; min-height: 355px; }
.mega-menu__panel { display: none; min-width: 0; }
.mega-menu__panel.is-active { display: block; animation: sgMegaPanelIn .22s ease both; }
.mega-menu__panel:focus { outline: none; }
@keyframes sgMegaPanelIn {
  from { opacity: 0; transform: translateY(5px); }
  to { opacity: 1; transform: translateY(0); }
}
.mega-menu__showcase {
  display: grid;
  grid-template-columns: minmax(220px, .78fr) minmax(0, 1.22fr);
  align-items: stretch;
  gap: 18px;
  min-width: 0;
}
.mega-menu__photo-card {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  isolation: isolate;
  min-width: 0;
  min-height: 350px;
  padding: 22px;
  overflow: hidden;
  border: 1px solid rgba(9,43,26,.1);
  border-radius: 20px;
  color: #fff;
  background: #153a25;
  box-shadow: 0 12px 30px rgba(8,39,25,.15);
  text-decoration: none;
}
.mega-menu__photo-card::before {
  position: absolute;
  z-index: -1;
  inset: 0;
  content: "";
  background: linear-gradient(180deg, rgba(7,28,17,.03) 15%, rgba(7,28,17,.12) 42%, rgba(5,27,17,.88) 100%);
}
.mega-menu__photo-card img {
  position: absolute;
  z-index: -2;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform .45s cubic-bezier(.2,.7,.2,1);
}
.mega-menu__photo-card:hover img { transform: scale(1.055); }
.mega-menu__photo-card:focus-visible {
  outline: 3px solid #d9f53c;
  outline-offset: 3px;
}
.mega-menu__photo-kicker {
  margin-bottom: 10px;
  color: #d9f53c;
  font-size: 9px;
  font-weight: 900;
  letter-spacing: .16em;
}
.mega-menu__photo-title {
  max-width: 330px;
  color: #fff;
  font-size: clamp(18px, 1.8vw, 25px);
  font-weight: 900;
  line-height: 1.12;
  text-wrap: balance;
}
.mega-menu__photo-action {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  width: fit-content;
  margin-top: 16px;
  padding: 10px 13px;
  border: 1px solid rgba(255,255,255,.28);
  border-radius: 999px;
  color: #102b1c;
  background: #d9f53c;
  font-size: 10px;
  font-weight: 900;
  transition: gap .2s ease, background .2s ease, transform .2s ease;
}
.mega-menu__external { width: 14px; height: 14px; flex: none; }
.mega-menu__photo-card:hover .mega-menu__photo-action {
  gap: 13px;
  background: #e8fb69;
  transform: translateY(-2px);
}
.mega-menu__subcategory-area { min-width: 0; padding: 2px 2px 6px 0; }
.mega-menu__subcategory-heading {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin: 0 0 13px;
  padding: 3px 1px 11px;
  border-bottom: 1px solid #e7eee2;
  color: #173c26;
  font-size: 13px;
  font-weight: 900;
}
.mega-menu__subcategory-count {
  flex: none;
  padding: 5px 8px;
  border-radius: 999px;
  color: #4a762c;
  background: #f0f6e8;
  font-size: 9px;
  font-weight: 850;
  letter-spacing: .04em;
}
.mega-menu__subcategories {
  columns: 2;
  column-gap: 12px;
  min-width: 0;
}
.mega-menu__subcategory {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  min-height: 70px;
  margin: 0 0 11px;
  padding: 13px 13px 13px 15px;
  break-inside: avoid;
  border: 1px solid #e1eadb;
  border-left: 4px solid #c8dcb9;
  border-radius: 13px;
  color: #264b30;
  background: linear-gradient(135deg, #fff 0%, #f9fcf6 100%);
  box-shadow: 0 5px 15px rgba(8,39,25,.045);
  text-decoration: none;
  font-size: 11px;
  font-weight: 820;
  line-height: 1.35;
  transition: color .2s ease, border-color .2s ease, background .2s ease,
              box-shadow .2s ease, transform .2s ease;
}
.mega-menu__subcategory:nth-child(4n+1) { min-height: 82px; }
.mega-menu__subcategory:nth-child(4n+2) { min-height: 66px; }
.mega-menu__subcategory:nth-child(4n+3) { min-height: 74px; }
.mega-menu__subcategory:nth-child(4n) { min-height: 60px; }
.mega-menu__subcategory-label { min-width: 0; }
.mega-menu__subcategory-arrow {
  flex: none;
  width: 27px;
  height: 27px;
  border-radius: 9px;
  background: #edf5e6;
  color: #4d812e;
}
.mega-menu__subcategory:hover,
.mega-menu__subcategory:focus-visible {
  z-index: 1;
  border-color: #a7cf7e;
  border-left-color: #5b9e16;
  outline: none;
  color: #10351f;
  background: linear-gradient(115deg, #eaf6dc 0%, #f6fbe9 65%, #e4f2c5 100%);
  box-shadow: 0 12px 25px rgba(42,91,29,.15);
  transform: translateY(-3px);
}
.mega-menu__subcategory:hover .mega-menu__subcategory-arrow,
.mega-menu__subcategory:focus-visible .mega-menu__subcategory-arrow {
  color: #fff;
  background: #397c23;
  transform: translateX(3px);
}
.mega-menu__bottom { position: relative; }
@media (max-width: 1080px) {
  .mega-menu__layout { grid-template-columns: minmax(205px, 235px) minmax(0, 1fr); gap: 16px; }
  .mega-menu__showcase { grid-template-columns: minmax(190px, .7fr) minmax(0, 1.3fr); gap: 13px; }
  .mega-menu__photo-card { min-height: 330px; padding: 17px; }
  .mega-menu__subcategory { padding: 11px; font-size: 10.5px; }
}
@media (max-width: 860px) {
  .mega-menu__layout { grid-template-columns: 1fr; gap: 15px; }
  .mega-menu__sidebar {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
    padding: 0 0 13px;
    border-right: 0;
    border-bottom: 1px solid #e5eee0;
  }
  .mega-menu__category { min-height: 54px; grid-template-columns: 32px minmax(0,1fr) 18px; gap: 7px; padding: 8px; font-size: 11px; }
  .mega-menu__category-icon { width: 31px; height: 31px; border-radius: 9px; }
  .mega-menu__category-icon svg { width: 17px; height: 17px; }
  .mega-menu__content { min-height: 0; }
  .mega-menu__showcase { grid-template-columns: minmax(190px, .72fr) minmax(0, 1.28fr); }
}
@media (max-width: 600px) {
  .mega-menu { width: calc(100vw - 16px); max-height: 78vh; padding: 0 10px 13px; }
  .mega-menu__top { margin: 0 -10px 12px; padding: 15px 13px; }
  .mega-menu__sidebar { grid-template-columns: repeat(2, minmax(0,1fr)); gap: 7px; }
  .mega-menu__category { grid-template-columns: 27px minmax(0,1fr) 15px; gap: 6px; min-height: 49px; padding: 7px; font-size: 10px; }
  .mega-menu__category-icon { width: 26px; height: 26px; }
  .mega-menu__category-icon svg { width: 15px; height: 15px; }
  .mega-menu__showcase { grid-template-columns: 1fr; gap: 13px; }
  .mega-menu__photo-card { min-height: 180px; padding: 17px; }
  .mega-menu__photo-title { font-size: 20px; }
  .mega-menu__subcategory-heading { font-size: 12px; }
  .mega-menu__subcategories { columns: 2; column-gap: 8px; }
  .mega-menu__subcategory {
    min-height: 64px;
    margin-bottom: 8px;
    padding: 10px 8px 10px 10px;
    border-radius: 11px;
    border-left-width: 3px;
    font-size: 10px;
  }
  .mega-menu__subcategory:nth-child(4n+1) { min-height: 74px; }
  .mega-menu__subcategory:nth-child(4n+2) { min-height: 58px; }
  .mega-menu__subcategory:nth-child(4n+3) { min-height: 68px; }
  .mega-menu__subcategory:nth-child(4n) { min-height: 56px; }
  .mega-menu__subcategory-arrow { width: 23px; height: 23px; }
  .mega-menu__arrow { width: 14px; height: 14px; }
}
@media (prefers-reduced-motion: reduce) {
  .mega-menu__category,
  .mega-menu__category-icon,
  .mega-menu__category-arrow,
  .mega-menu__photo-card img,
  .mega-menu__photo-action,
  .mega-menu__subcategory,
  .mega-menu__subcategory-arrow,
  .mega-menu__panel.is-active {
    transition: none !important;
    animation: none !important;
  }
}


/* SG_MOBILE_TWO_COLUMN_CATALOG_2026_12_06 */
.sg-mobile-mega-intro {
  margin: 0 0 9px;
  color: #647568;
  font-size: 10px;
  font-weight: 700;
  line-height: 1.4;
}
.sg-mobile-mega-layout {
  display: grid !important;
  grid-template-columns: minmax(104px, .76fr) minmax(0, 1.24fr) !important;
  gap: 9px !important;
  align-items: start;
  min-width: 0;
  padding: 3px 0 12px;
}
.sg-mobile-mega-layout .mega-menu__sidebar {
  display: grid !important;
  grid-template-columns: minmax(0, 1fr) !important;
  gap: 6px;
  min-width: 0;
  padding: 0 7px 0 0;
  border-right: 1px solid #e5eee0;
  border-bottom: 0;
}
.sg-mobile-mega-layout .mega-menu__category {
  display: flex;
  justify-content: flex-start;
  min-width: 0;
  min-height: 44px;
  padding: 7px 8px;
  border-radius: 10px;
  font-size: 9px;
  line-height: 1.22;
  text-align: left;
}
.sg-mobile-mega-layout .mega-menu__category-icon,
.sg-mobile-mega-layout .mega-menu__category-arrow { display: none; }
.sg-mobile-mega-layout .mega-menu__category-label { min-width: 0; overflow-wrap: anywhere; }
.sg-mobile-mega-layout .mega-menu__content { min-width: 0; min-height: 0; }
.sg-mobile-mega-layout .mega-menu__panel { min-width: 0; }
.sg-mobile-mega-layout .mega-menu__showcase {
  display: grid !important;
  grid-template-columns: minmax(0, 1fr) !important;
  gap: 9px;
}
.sg-mobile-mega-layout .mega-menu__photo-card {
  min-height: 112px;
  padding: 10px;
  border-radius: 12px;
}
.sg-mobile-mega-layout .mega-menu__photo-kicker { margin-bottom: 5px; font-size: 7px; }
.sg-mobile-mega-layout .mega-menu__photo-title { font-size: 12px; line-height: 1.12; }
.sg-mobile-mega-layout .mega-menu__photo-action {
  gap: 5px;
  margin-top: 7px;
  padding: 6px 8px;
  font-size: 8px;
}
.sg-mobile-mega-layout .mega-menu__external { width: 11px; height: 11px; }
.sg-mobile-mega-layout .mega-menu__subcategory-area { min-width: 0; padding: 0; }
.sg-mobile-mega-layout .mega-menu__subcategory-heading {
  gap: 5px;
  margin: 0 0 7px;
  padding: 0 0 6px;
  font-size: 9px;
}
.sg-mobile-mega-layout .mega-menu__subcategory-count { padding: 4px 5px; font-size: 7px; }
.sg-mobile-mega-layout .mega-menu__subcategories {
  columns: 2 !important;
  column-gap: 6px;
}
.sg-mobile-mega-layout .mega-menu__subcategory {
  min-height: 56px !important;
  margin: 0 0 6px;
  padding: 7px;
  border-left-width: 2px;
  border-radius: 9px;
  font-size: 8px;
  line-height: 1.25;
  gap: 4px;
  overflow-wrap: anywhere;
}
.sg-mobile-mega-layout .mega-menu__subcategory-arrow {
  flex: none;
  width: 18px;
  height: 18px;
  border-radius: 6px;
}
.sg-mobile-mega-layout .mega-menu__arrow { width: 11px; height: 11px; }
.sg-mobile-service-fallback {
  margin: 2px 0 8px;
  border: 1px solid #e2ebdb;
  border-radius: 12px;
  background: #f9fcf6;
}
.sg-mobile-service-fallback > summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 12px 13px;
  color: #36573c;
  cursor: pointer;
  list-style: none;
  font-size: 10px;
  font-weight: 850;
}
.sg-mobile-service-fallback > summary::-webkit-details-marker { display: none; }
.sg-mobile-service-fallback > summary::after {
  content: "+";
  color: #5b9e16;
  font-size: 17px;
  line-height: 1;
}
.sg-mobile-service-fallback[open] > summary::after { content: "−"; }
.sg-mobile-service-fallback > .sg-mobile-service-groups {
  padding: 0 9px 10px;
}
@media (max-width: 359px) {
  .sg-mobile-mega-layout {
    grid-template-columns: minmax(0, 1fr) !important;
  }
  .sg-mobile-mega-layout .mega-menu__sidebar {
    grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
    padding: 0 0 8px;
    border-right: 0;
    border-bottom: 1px solid #e5eee0;
  }
  .sg-mobile-mega-layout .mega-menu__photo-card { min-height: 100px; }
}


/* SG_MENU_PHOTO_RIGHT_COMPACT_SUBCATS_2026_12_06 */
@media screen and (min-width: 1200px) {
  .main-nav .mega-menu__layout[data-mega-menu]:not(.sg-mobile-mega-layout) .mega-menu__showcase {
    display: grid !important;
    grid-template-columns: minmax(0, 1.2fr) minmax(320px, .8fr) !important;
    gap: 18px !important;
    align-items: stretch !important;
  }
  .main-nav .mega-menu__layout[data-mega-menu]:not(.sg-mobile-mega-layout) .mega-menu__subcategory-area {
    grid-column: 1 !important;
    grid-row: 1 !important;
    min-width: 0 !important;
  }
  .main-nav .mega-menu__layout[data-mega-menu]:not(.sg-mobile-mega-layout) .mega-menu__photo-card {
    grid-column: 2 !important;
    grid-row: 1 !important;
    min-width: 0 !important;
    min-height: 330px;
    height: 100%;
  }
  .main-nav .mega-menu__layout[data-mega-menu]:not(.sg-mobile-mega-layout) .mega-menu__subcategory {
    box-sizing: border-box !important;
    height: 48px !important;
    min-height: 48px !important;
    max-height: 48px !important;
    padding: 8px 12px !important;
    font-size: 12px !important;
    line-height: 1.2 !important;
    gap: 8px !important;
    align-items: center !important;
  }
  .main-nav .mega-menu__layout[data-mega-menu]:not(.sg-mobile-mega-layout) .mega-menu__subcategory-label {
    display: -webkit-box !important;
    -webkit-box-orient: vertical !important;
    -webkit-line-clamp: 2 !important;
    overflow: hidden !important;
    max-height: 29px !important;
  }
}

</style>
<link rel="stylesheet" href="/css/homepage-system.css?v=20261206-1">
<meta property="og:url" content="<?= htmlspecialchars($sgCanonicalUrl, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8') ?>">
<meta name="twitter:card" content="summary_large_image">
<?php if (isset($pageStylesheetUrl) && is_string($pageStylesheetUrl) && preg_match('~^/css/[A-Za-z0-9._/-]+(?:\?[A-Za-z0-9._=&-]+)?$~', $pageStylesheetUrl)): ?>
<link rel="stylesheet" href="<?= htmlspecialchars($pageStylesheetUrl, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8') ?>">
<?php endif; ?>
<link rel="stylesheet" href="/css/site-enhancements.css?v=20261130-4">
<link rel="stylesheet" href="/css/service-pages.css?v=20261207-request-copy-contrast1">
</head>
<body>
  <a class="skip-link" href="#main">Перейти к содержанию</a>
  <header class="site-header">
    <div class="wrap header-inner">
      <a class="brand" href="/" aria-label="Строй Гарант — земляные работы и благоустройство участков">
        <span class="brand-logo-frame" aria-hidden="true"><img class="brand-logo-image" src="/assets/logo-excavator-symbol.png?v=20261129-3" alt="" width="1024" height="1024" fetchpriority="high" decoding="async"></span>
        <span class="brand-copy"><span class="brand-wordmark">Строй Гарант</span><span class="brand-subtitle">Земляные работы и благоустройство участков</span></span>
      </a>
      <div class="sg-mobile-header-tools">
        <button class="sg-mobile-menu-toggle" id="sg-mobile-nav-toggle" type="button" aria-controls="sg-mobile-nav" aria-expanded="false" aria-label="Открыть меню сайта">
          <svg class="sg-mobile-burger sg-menu-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path class="sg-menu-svg__line--1" d="M4 7h16"/><path class="sg-menu-svg__line--2" d="M4 12h16"/><path class="sg-menu-svg__line--3" d="M4 17h16"/></svg>
        </button>
        <button class="sg-mobile-call-link" id="sg-mobile-contact-trigger" type="button" aria-controls="sg-contact-drawer" aria-expanded="false" aria-label="Открыть контакты Строй Гарант">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 3h3l2 5-2 2c1 2 3 4 5 5l2-2 5 2v3c0 1-1 2-2 2C10 20 4 14 4 5c0-1 1-2 3-2Z"/></svg>
        </button>
      </div>
      <nav class="main-nav" aria-label="Основная навигация">

      <details class="nav-services">
        <summary aria-expanded="false" aria-label="Открыть меню услуг" title="Меню"><span class="menu-burger" aria-hidden="true"><svg class="sg-menu-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path class="sg-menu-svg__line--1" d="M4 7h16"/><path class="sg-menu-svg__line--2" d="M4 12h16"/><path class="sg-menu-svg__line--3" d="M4 17h16"/></svg></span></summary>
        <div class="mega-menu" aria-label="Каталог услуг">
          <div class="mega-menu__top">
            <div class="mega-menu__intro">
              <span class="mega-menu__eyebrow">Каталог направлений</span>
              <strong>Всё для вашего участка — в одном месте</strong>
              <span>Наведите на направление слева — справа появятся фотография и подкатегории с прямыми ссылками.</span>
            </div>
            <a class="mega-menu__all" href="/uslugi/">Все услуги <svg class="sg-header-link-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/></svg></a>
          </div>
          <div class="mega-menu__layout" data-mega-menu><div class="mega-menu__sidebar" role="tablist" aria-label="Родительские категории услуг"><button class="mega-menu__category is-active" type="button" role="tab" id="sg-mega-tab-1" aria-controls="sg-mega-panel-1" aria-selected="true" tabindex="0" data-mega-tab="1"><span class="mega-menu__category-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 4C10 4 5 7 4 14c0 3 2 5 5 5 7-1 10-6 11-15Z"/><path d="M4 21c3-6 7-9 13-13"/></svg></span><span class="mega-menu__category-label">Ландшафтный дизайн</span><span class="mega-menu__category-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></button><button class="mega-menu__category" type="button" role="tab" id="sg-mega-tab-2" aria-controls="sg-mega-panel-2" aria-selected="false" tabindex="-1" data-mega-tab="2"><span class="mega-menu__category-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 17h15l2 2H5z"/><path d="M7 17v-5h6l3 5M13 12l3-4 3 2-2 4"/></svg></span><span class="mega-menu__category-label">Ландшафтные работы</span><span class="mega-menu__category-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></button><button class="mega-menu__category" type="button" role="tab" id="sg-mega-tab-3" aria-controls="sg-mega-panel-3" aria-selected="false" tabindex="-1" data-mega-tab="3"><span class="mega-menu__category-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3C9 8 5 11 5 15a7 7 0 0 0 14 0c0-4-4-7-7-12Z"/></svg></span><span class="mega-menu__category-label">Инженерные коммуникации</span><span class="mega-menu__category-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></button><button class="mega-menu__category" type="button" role="tab" id="sg-mega-tab-4" aria-controls="sg-mega-panel-4" aria-selected="false" tabindex="-1" data-mega-tab="4"><span class="mega-menu__category-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21V10M12 10C7 9 5 6 5 4c4 0 7 2 7 6ZM12 10c0-4 3-6 7-6 0 4-2 7-7 8Z"/></svg></span><span class="mega-menu__category-label">Озеленение</span><span class="mega-menu__category-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></button><button class="mega-menu__category" type="button" role="tab" id="sg-mega-tab-5" aria-controls="sg-mega-panel-5" aria-selected="false" tabindex="-1" data-mega-tab="5"><span class="mega-menu__category-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z"/></svg></span><span class="mega-menu__category-label">Благоустройство</span><span class="mega-menu__category-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></button><button class="mega-menu__category" type="button" role="tab" id="sg-mega-tab-6" aria-controls="sg-mega-panel-6" aria-selected="false" tabindex="-1" data-mega-tab="6"><span class="mega-menu__category-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m4 18 2 2 12-12-2-2L4 18Z"/><path d="m14 4 2-2 4 4-2 2"/></svg></span><span class="mega-menu__category-label">Уборка и расчистка</span><span class="mega-menu__category-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></button><button class="mega-menu__category" type="button" role="tab" id="sg-mega-tab-7" aria-controls="sg-mega-panel-7" aria-selected="false" tabindex="-1" data-mega-tab="7"><span class="mega-menu__category-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 17h15l2 2H5z"/><path d="M8 17v-4h5l3 4M13 13l4-5 3 2-3 5"/></svg></span><span class="mega-menu__category-label">Снос и демонтаж</span><span class="mega-menu__category-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></button><button class="mega-menu__category" type="button" role="tab" id="sg-mega-tab-8" aria-controls="sg-mega-panel-8" aria-selected="false" tabindex="-1" data-mega-tab="8"><span class="mega-menu__category-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4M12 8v4l3 2"/></svg></span><span class="mega-menu__category-label">Инженерный замер</span><span class="mega-menu__category-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></button></div><div class="mega-menu__content"><section class="mega-menu__panel is-active" role="tabpanel" id="sg-mega-panel-1" aria-labelledby="sg-mega-tab-1" tabindex="0" data-mega-panel="1"><div class="mega-menu__showcase"><a class="mega-menu__photo-card" href="/uslugi/landshaftnyy-dizayn/" aria-label="Все услуги: Ландшафтный дизайн"><img src="/assets/urban-service-parent-01-landscape-design-2026.png" alt="Ландшафтный дизайн общественного двора между многоэтажными домами" loading="lazy" decoding="async"><span class="mega-menu__photo-kicker">НАПРАВЛЕНИЕ 01</span><span class="mega-menu__photo-title">Ландшафтный дизайн</span><span class="mega-menu__photo-action">Все услуги направления <svg class="mega-menu__external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/><path d="M17 13v6H5V7h6"/></svg></span></a><div class="mega-menu__subcategory-area"><div class="mega-menu__subcategory-heading"><span>Подкатегории направления</span><span class="mega-menu__subcategory-count">02 раздела</span></div><div class="mega-menu__subcategories"><a class="mega-menu__subcategory" href="/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/" title="Проектирование ландшафта" aria-label="Проектирование ландшафта"><span class="mega-menu__subcategory-label">Проектирование ландшафта</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/landshaftnyy-dizayn/drugie-uslugi/" title="Другие услуги" aria-label="Другие услуги"><span class="mega-menu__subcategory-label">Другие услуги</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></div></div></section><section class="mega-menu__panel" role="tabpanel" id="sg-mega-panel-2" aria-labelledby="sg-mega-tab-2" tabindex="0" data-mega-panel="2" hidden><div class="mega-menu__showcase"><a class="mega-menu__photo-card" href="/uslugi/landshaftnye-raboty/" aria-label="Все услуги: Ландшафтные работы"><img src="/assets/urban-service-parent-02-landscape-works-2026.png" alt="Земляные работы с компактным экскаватором возле городской многоэтажной застройки" loading="lazy" decoding="async"><span class="mega-menu__photo-kicker">НАПРАВЛЕНИЕ 02</span><span class="mega-menu__photo-title">Ландшафтные работы</span><span class="mega-menu__photo-action">Все услуги направления <svg class="mega-menu__external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/><path d="M17 13v6H5V7h6"/></svg></span></a><div class="mega-menu__subcategory-area"><div class="mega-menu__subcategory-heading"><span>Подкатегории направления</span><span class="mega-menu__subcategory-count">03 раздела</span></div><div class="mega-menu__subcategories"><a class="mega-menu__subcategory" href="/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/" title="Вспашка земли на дачном участке" aria-label="Вспашка земли на дачном участке"><span class="mega-menu__subcategory-label">Вспашка земли на дачном участке</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/landshaftnye-raboty/obustroystvo-gazona/" title="Обустройство газона" aria-label="Обустройство газона"><span class="mega-menu__subcategory-label">Обустройство газона</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/" title="Земляные работы и планировка" aria-label="Земляные работы и планировка"><span class="mega-menu__subcategory-label">Земляные работы и планировка</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></div></div></section><section class="mega-menu__panel" role="tabpanel" id="sg-mega-panel-3" aria-labelledby="sg-mega-tab-3" tabindex="0" data-mega-panel="3" hidden><div class="mega-menu__showcase"><a class="mega-menu__photo-card" href="/uslugi/inzhenernye-kommunikatsii/" aria-label="Все услуги: Инженерные коммуникации"><img src="/assets/urban-service-parent-03-engineering-communications-2026.png" alt="Монтаж инженерных и дренажных коммуникаций в траншее городской улицы" loading="lazy" decoding="async"><span class="mega-menu__photo-kicker">НАПРАВЛЕНИЕ 03</span><span class="mega-menu__photo-title">Инженерные коммуникации</span><span class="mega-menu__photo-action">Все услуги направления <svg class="mega-menu__external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/><path d="M17 13v6H5V7h6"/></svg></span></a><div class="mega-menu__subcategory-area"><div class="mega-menu__subcategory-heading"><span>Подкатегории направления</span><span class="mega-menu__subcategory-count">04 раздела</span></div><div class="mega-menu__subcategories"><a class="mega-menu__subcategory" href="/uslugi/inzhenernye-kommunikatsii/drenazhnye-sistemy/" title="Дренажные системы" aria-label="Дренажные системы"><span class="mega-menu__subcategory-label">Дренажные системы</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/inzhenernye-kommunikatsii/avtomaticheskiy-poliv/" title="Автоматический полив" aria-label="Автоматический полив"><span class="mega-menu__subcategory-label">Автоматический полив</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/inzhenernye-kommunikatsii/livnevaya-kanalizatsiya-i-vodootvedenie/" title="Ливневая канализация и водоотведение" aria-label="Ливневая канализация и водоотведение"><span class="mega-menu__subcategory-label">Ливневая канализация и водоотведение</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/inzhenernye-kommunikatsii/dopolnitelnye-raboty/" title="Дополнительные работы" aria-label="Дополнительные работы"><span class="mega-menu__subcategory-label">Дополнительные работы</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></div></div></section><section class="mega-menu__panel" role="tabpanel" id="sg-mega-panel-4" aria-labelledby="sg-mega-tab-4" tabindex="0" data-mega-panel="4" hidden><div class="mega-menu__showcase"><a class="mega-menu__photo-card" href="/uslugi/ozelenenie/" aria-label="Все услуги: Озеленение"><img src="/assets/urban-service-parent-04-greening-2026.png" alt="Озеленение общественной городской территории и посадка уличного дерева" loading="lazy" decoding="async"><span class="mega-menu__photo-kicker">НАПРАВЛЕНИЕ 04</span><span class="mega-menu__photo-title">Озеленение</span><span class="mega-menu__photo-action">Все услуги направления <svg class="mega-menu__external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/><path d="M17 13v6H5V7h6"/></svg></span></a><div class="mega-menu__subcategory-area"><div class="mega-menu__subcategory-heading"><span>Подкатегории направления</span><span class="mega-menu__subcategory-count">01 раздела</span></div><div class="mega-menu__subcategories"><a class="mega-menu__subcategory" href="/uslugi/ozelenenie/posadka-rasteniy/" title="Посадка растений" aria-label="Посадка растений"><span class="mega-menu__subcategory-label">Посадка растений</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></div></div></section><section class="mega-menu__panel" role="tabpanel" id="sg-mega-panel-5" aria-labelledby="sg-mega-tab-5" tabindex="0" data-mega-panel="5" hidden><div class="mega-menu__showcase"><a class="mega-menu__photo-card" href="/uslugi/blagoustroystvo/" aria-label="Все услуги: Благоустройство"><img src="/assets/urban-service-parent-05-site-improvement-2026.png" alt="Укладка тротуарной плитки и бордюров на городской пешеходной территории" loading="lazy" decoding="async"><span class="mega-menu__photo-kicker">НАПРАВЛЕНИЕ 05</span><span class="mega-menu__photo-title">Благоустройство</span><span class="mega-menu__photo-action">Все услуги направления <svg class="mega-menu__external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/><path d="M17 13v6H5V7h6"/></svg></span></a><div class="mega-menu__subcategory-area"><div class="mega-menu__subcategory-heading"><span>Подкатегории направления</span><span class="mega-menu__subcategory-count">05 раздела</span></div><div class="mega-menu__subcategories"><a class="mega-menu__subcategory" href="/uslugi/blagoustroystvo/moshchenie-i-plitka/" title="Мощение и плитка" aria-label="Мощение и плитка"><span class="mega-menu__subcategory-label">Мощение и плитка</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/" title="Отмостка вокруг дома" aria-label="Отмостка вокруг дома"><span class="mega-menu__subcategory-label">Отмостка вокруг дома</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/blagoustroystvo/parkovki-i-zaezdy/" title="Парковки и заезды" aria-label="Парковки и заезды"><span class="mega-menu__subcategory-label">Парковки и заезды</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/" title="Дорожки и покрытия" aria-label="Дорожки и покрытия"><span class="mega-menu__subcategory-label">Дорожки и покрытия</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/blagoustroystvo/drugie-raboty/" title="Другие работы" aria-label="Другие работы"><span class="mega-menu__subcategory-label">Другие работы</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></div></div></section><section class="mega-menu__panel" role="tabpanel" id="sg-mega-panel-6" aria-labelledby="sg-mega-tab-6" tabindex="0" data-mega-panel="6" hidden><div class="mega-menu__showcase"><a class="mega-menu__photo-card" href="/uslugi/uborka-i-raschistka/" aria-label="Все услуги: Уборка и расчистка"><img src="/assets/urban-service-parent-06-cleanup-clearing-2026.png" alt="Уборка и расчистка городской строительной площадки после работ" loading="lazy" decoding="async"><span class="mega-menu__photo-kicker">НАПРАВЛЕНИЕ 06</span><span class="mega-menu__photo-title">Уборка и расчистка</span><span class="mega-menu__photo-action">Все услуги направления <svg class="mega-menu__external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/><path d="M17 13v6H5V7h6"/></svg></span></a><div class="mega-menu__subcategory-area"><div class="mega-menu__subcategory-heading"><span>Подкатегории направления</span><span class="mega-menu__subcategory-count">05 раздела</span></div><div class="mega-menu__subcategories"><a class="mega-menu__subcategory" href="/uslugi/uborka-i-raschistka/obrezka-derevev-i-kustarnikov/" title="Обрезка деревьев и кустарников" aria-label="Обрезка деревьев и кустарников"><span class="mega-menu__subcategory-label">Обрезка деревьев и кустарников</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/uborka-i-raschistka/korchyovka-i-udalenie-pney/" title="Корчёвка и удаление пней" aria-label="Корчёвка и удаление пней"><span class="mega-menu__subcategory-label">Корчёвка и удаление пней</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/uborka-i-raschistka/udalenie-derevev/" title="Удаление деревьев" aria-label="Удаление деревьев"><span class="mega-menu__subcategory-label">Удаление деревьев</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/uborka-i-raschistka/raschistka-territorii/" title="Расчистка территории" aria-label="Расчистка территории"><span class="mega-menu__subcategory-label">Расчистка территории</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/uborka-i-raschistka/uborka-snega/" title="Уборка снега" aria-label="Уборка снега"><span class="mega-menu__subcategory-label">Уборка снега</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></div></div></section><section class="mega-menu__panel" role="tabpanel" id="sg-mega-panel-7" aria-labelledby="sg-mega-tab-7" tabindex="0" data-mega-panel="7" hidden><div class="mega-menu__showcase"><a class="mega-menu__photo-card" href="/uslugi/snos-i-demontazh/" aria-label="Все услуги: Снос и демонтаж"><img src="/assets/urban-service-parent-07-demolition-2026.png" alt="Контролируемый демонтаж строения на городской площадке" loading="lazy" decoding="async"><span class="mega-menu__photo-kicker">НАПРАВЛЕНИЕ 07</span><span class="mega-menu__photo-title">Снос и демонтаж</span><span class="mega-menu__photo-action">Все услуги направления <svg class="mega-menu__external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/><path d="M17 13v6H5V7h6"/></svg></span></a><div class="mega-menu__subcategory-area"><div class="mega-menu__subcategory-heading"><span>Подкатегории направления</span><span class="mega-menu__subcategory-count">04 раздела</span></div><div class="mega-menu__subcategories"><a class="mega-menu__subcategory" href="/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/" title="Демонтаж домов и сооружений" aria-label="Демонтаж домов и сооружений"><span class="mega-menu__subcategory-label">Демонтаж домов и сооружений</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/snos-i-demontazh/demontazh-fundamenta/" title="Демонтаж фундамента" aria-label="Демонтаж фундамента"><span class="mega-menu__subcategory-label">Демонтаж фундамента</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/snos-i-demontazh/demontazh-zaborov/" title="Демонтаж заборов" aria-label="Демонтаж заборов"><span class="mega-menu__subcategory-label">Демонтаж заборов</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/" title="Другие демонтажные работы" aria-label="Другие демонтажные работы"><span class="mega-menu__subcategory-label">Другие демонтажные работы</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></div></div></section><section class="mega-menu__panel" role="tabpanel" id="sg-mega-panel-8" aria-labelledby="sg-mega-tab-8" tabindex="0" data-mega-panel="8" hidden><div class="mega-menu__showcase"><a class="mega-menu__photo-card" href="/uslugi/inzhenernyy-zamer/" aria-label="Все услуги: Инженерный замер"><img src="/assets/urban-service-parent-08-engineering-survey-2026.png" alt="Геодезист выполняет инженерные измерения на городской улице" loading="lazy" decoding="async"><span class="mega-menu__photo-kicker">НАПРАВЛЕНИЕ 08</span><span class="mega-menu__photo-title">Инженерный замер</span><span class="mega-menu__photo-action">Все услуги направления <svg class="mega-menu__external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/><path d="M17 13v6H5V7h6"/></svg></span></a><div class="mega-menu__subcategory-area"><div class="mega-menu__subcategory-heading"><span>Подкатегории направления</span><span class="mega-menu__subcategory-count">01 раздела</span></div><div class="mega-menu__subcategories"><a class="mega-menu__subcategory" href="/uslugi/inzhenernyy-zamer/geodeziya-i-izmereniya/" title="Геодезия и измерения" aria-label="Геодезия и измерения"><span class="mega-menu__subcategory-label">Геодезия и измерения</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></div></div></section></div></div>
          <div class="mega-menu__bottom"><span class="mega-menu__leaf" aria-hidden="true"><svg class="sg-sparkle-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2.8 14.7 9.3 21.2 12 14.7 14.7 12 21.2 9.3 14.7 2.8 12 9.3 9.3Z"/></svg></span><span>От подготовки участка до завершённых деталей благоустройства</span><a href="/kontakty/">Обсудить задачу <svg class="sg-header-arrow-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 12h16"/><path d="m13 5 7 7-7 7"/></svg></a></div>
        </div>
      </details>

<script>
/* SG_TWO_COLUMN_MASONRY_MEGA_MENU_2026_12_06 */
(function () {
  function initTwoColumnMegaMenu() {
    document.querySelectorAll('[data-mega-menu]').forEach(function (root) {
      if (root.dataset.megaReady === 'true') return;
      var tabs = Array.prototype.slice.call(root.querySelectorAll('[data-mega-tab]'));
      var panels = Array.prototype.slice.call(root.querySelectorAll('[data-mega-panel]'));
      if (!tabs.length || !panels.length) return;

      function activate(key) {
        tabs.forEach(function (tab) {
          var active = tab.getAttribute('data-mega-tab') === key;
          tab.classList.toggle('is-active', active);
          tab.setAttribute('aria-selected', active ? 'true' : 'false');
          tab.tabIndex = active ? 0 : -1;
        });
        panels.forEach(function (panel) {
          var active = panel.getAttribute('data-mega-panel') === key;
          panel.classList.toggle('is-active', active);
          panel.hidden = !active;
        });
        root.setAttribute('data-active-category', key);
      }

      tabs.forEach(function (tab, index) {
        var key = tab.getAttribute('data-mega-tab');
        tab.addEventListener('pointerenter', function () {
          if (window.matchMedia && window.matchMedia('(hover: hover) and (pointer: fine)').matches) {
            activate(key);
          }
        });
        tab.addEventListener('focus', function () { activate(key); });
        tab.addEventListener('click', function () { activate(key); });
        tab.addEventListener('keydown', function (event) {
          var nextIndex = index;
          if (event.key === 'ArrowDown' || event.key === 'ArrowRight') nextIndex = (index + 1) % tabs.length;
          else if (event.key === 'ArrowUp' || event.key === 'ArrowLeft') nextIndex = (index - 1 + tabs.length) % tabs.length;
          else if (event.key === 'Home') nextIndex = 0;
          else if (event.key === 'End') nextIndex = tabs.length - 1;
          else return;
          event.preventDefault();
          tabs[nextIndex].focus();
          activate(tabs[nextIndex].getAttribute('data-mega-tab'));
        });
      });

      root.dataset.megaReady = 'true';
      activate(tabs[0].getAttribute('data-mega-tab'));
    });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initTwoColumnMegaMenu, { once: true });
  } else {
    initTwoColumnMegaMenu();
  }
})();
</script>

        <a href="/">Главная</a>
        <a href="/o-kompanii/">О компании</a>
        <a href="/raboty/">Примеры работ</a>
        <a href="/proekty/">Проекты</a>
        <a href="/otzyvy/">Отзывы</a>
        <a href="/kontakty/">Контакты</a>
      </nav>
      <div class="header-action">
        <button class="contact-mini sg-contact-trigger" id="sg-contact-trigger" type="button" aria-controls="sg-contact-drawer" aria-expanded="false" aria-label="Открыть контакты Строй Гарант">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 3h3l2 5-2 2c1 2 3 4 5 5l2-2 5 2v3c0 1-1 2-2 2C10 20 4 14 4 5c0-1 1-2 3-2Z"/></svg>
          <div><strong>+7 (903) 725-20-15</strong><span class="sg-contact-hint">Нажмите для контактов</span></div>
        </button>
        <button class="btn" type="button" data-modal-open="callback">Вызвать мастера <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 12h15M13 5l7 7-7 7"/></svg></button>
      </div>
    </div>
  </header>
<div class="sg-mobile-nav-backdrop" id="sg-mobile-nav-backdrop" aria-hidden="true"></div>
<aside class="sg-mobile-nav" id="sg-mobile-nav" role="dialog" aria-modal="true" aria-labelledby="sg-mobile-nav-title" aria-hidden="true" tabindex="-1" inert>
 <div class="sg-mobile-nav-header">
  <div class="sg-mobile-nav-brandline"><span class="sg-mobile-nav-dot"></span> СТРОЙ ГАРАНТ · НАВИГАЦИЯ</div>
  <button class="sg-mobile-nav-close" type="button" aria-label="Закрыть меню" data-sg-mobile-close><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg></button>
  <h2 id="sg-mobile-nav-title">Меню сайта</h2>
  <p>Выберите нужный раздел или направление работ</p>
 </div>
 <nav class="sg-mobile-nav-primary" aria-label="Основные разделы сайта"><a class="sg-mobile-nav-link" href="/">Главная</a><a class="sg-mobile-nav-link" href="/o-kompanii/">О компании</a><a class="sg-mobile-nav-link" href="/raboty/">Примеры работ</a><a class="sg-mobile-nav-link" href="/proekty/">Проекты</a><a class="sg-mobile-nav-link" href="/otzyvy/">Отзывы</a><a class="sg-mobile-nav-link" href="/kontakty/">Контакты</a></nav>
 <div class="sg-mobile-nav-catalog"><p class="sg-mobile-nav-kicker">УСЛУГИ И НАПРАВЛЕНИЯ</p><div class="sg-mobile-mega-intro">Нажмите на направление — справа появятся фотография и подкатегории</div><div class="mega-menu__layout sg-mobile-mega-layout" data-mega-menu><div class="mega-menu__sidebar" role="tablist" aria-label="Родительские категории услуг"><button class="mega-menu__category is-active" type="button" role="tab" id="sg-mobile-mega-tab-1" aria-controls="sg-mobile-mega-panel-1" aria-selected="true" tabindex="0" data-mega-tab="1"><span class="mega-menu__category-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 4C10 4 5 7 4 14c0 3 2 5 5 5 7-1 10-6 11-15Z"/><path d="M4 21c3-6 7-9 13-13"/></svg></span><span class="mega-menu__category-label">Ландшафтный дизайн</span><span class="mega-menu__category-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></button><button class="mega-menu__category" type="button" role="tab" id="sg-mobile-mega-tab-2" aria-controls="sg-mobile-mega-panel-2" aria-selected="false" tabindex="-1" data-mega-tab="2"><span class="mega-menu__category-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 17h15l2 2H5z"/><path d="M7 17v-5h6l3 5M13 12l3-4 3 2-2 4"/></svg></span><span class="mega-menu__category-label">Ландшафтные работы</span><span class="mega-menu__category-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></button><button class="mega-menu__category" type="button" role="tab" id="sg-mobile-mega-tab-3" aria-controls="sg-mobile-mega-panel-3" aria-selected="false" tabindex="-1" data-mega-tab="3"><span class="mega-menu__category-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3C9 8 5 11 5 15a7 7 0 0 0 14 0c0-4-4-7-7-12Z"/></svg></span><span class="mega-menu__category-label">Инженерные коммуникации</span><span class="mega-menu__category-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></button><button class="mega-menu__category" type="button" role="tab" id="sg-mobile-mega-tab-4" aria-controls="sg-mobile-mega-panel-4" aria-selected="false" tabindex="-1" data-mega-tab="4"><span class="mega-menu__category-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21V10M12 10C7 9 5 6 5 4c4 0 7 2 7 6ZM12 10c0-4 3-6 7-6 0 4-2 7-7 8Z"/></svg></span><span class="mega-menu__category-label">Озеленение</span><span class="mega-menu__category-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></button><button class="mega-menu__category" type="button" role="tab" id="sg-mobile-mega-tab-5" aria-controls="sg-mobile-mega-panel-5" aria-selected="false" tabindex="-1" data-mega-tab="5"><span class="mega-menu__category-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z"/></svg></span><span class="mega-menu__category-label">Благоустройство</span><span class="mega-menu__category-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></button><button class="mega-menu__category" type="button" role="tab" id="sg-mobile-mega-tab-6" aria-controls="sg-mobile-mega-panel-6" aria-selected="false" tabindex="-1" data-mega-tab="6"><span class="mega-menu__category-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m4 18 2 2 12-12-2-2L4 18Z"/><path d="m14 4 2-2 4 4-2 2"/></svg></span><span class="mega-menu__category-label">Уборка и расчистка</span><span class="mega-menu__category-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></button><button class="mega-menu__category" type="button" role="tab" id="sg-mobile-mega-tab-7" aria-controls="sg-mobile-mega-panel-7" aria-selected="false" tabindex="-1" data-mega-tab="7"><span class="mega-menu__category-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 17h15l2 2H5z"/><path d="M8 17v-4h5l3 4M13 13l4-5 3 2-3 5"/></svg></span><span class="mega-menu__category-label">Снос и демонтаж</span><span class="mega-menu__category-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></button><button class="mega-menu__category" type="button" role="tab" id="sg-mobile-mega-tab-8" aria-controls="sg-mobile-mega-panel-8" aria-selected="false" tabindex="-1" data-mega-tab="8"><span class="mega-menu__category-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="8"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4M12 8v4l3 2"/></svg></span><span class="mega-menu__category-label">Инженерный замер</span><span class="mega-menu__category-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></button></div><div class="mega-menu__content"><section class="mega-menu__panel is-active" role="tabpanel" id="sg-mobile-mega-panel-1" aria-labelledby="sg-mobile-mega-tab-1" tabindex="0" data-mega-panel="1" ><div class="mega-menu__showcase"><a class="mega-menu__photo-card" href="/uslugi/landshaftnyy-dizayn/" aria-label="Все услуги: Ландшафтный дизайн"><img src="/assets/urban-service-parent-01-landscape-design-2026.png" alt="Ландшафтный дизайн общественного двора между многоэтажными домами" loading="lazy" decoding="async"><span class="mega-menu__photo-kicker">НАПРАВЛЕНИЕ 01</span><span class="mega-menu__photo-title">Ландшафтный дизайн</span><span class="mega-menu__photo-action">Все услуги направления <svg class="mega-menu__external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/><path d="M17 13v6H5V7h6"/></svg></span></a><div class="mega-menu__subcategory-area"><div class="mega-menu__subcategory-heading"><span>Подкатегории</span><span class="mega-menu__subcategory-count">02 раздела</span></div><div class="mega-menu__subcategories"><a class="mega-menu__subcategory" href="/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/" title="Проектирование ландшафта" aria-label="Проектирование ландшафта"><span class="mega-menu__subcategory-label">Проектирование ландшафта</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/landshaftnyy-dizayn/drugie-uslugi/" title="Другие услуги" aria-label="Другие услуги"><span class="mega-menu__subcategory-label">Другие услуги</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></div></div></section><section class="mega-menu__panel" role="tabpanel" id="sg-mobile-mega-panel-2" aria-labelledby="sg-mobile-mega-tab-2" tabindex="0" data-mega-panel="2" hidden><div class="mega-menu__showcase"><a class="mega-menu__photo-card" href="/uslugi/landshaftnye-raboty/" aria-label="Все услуги: Ландшафтные работы"><img src="/assets/urban-service-parent-02-landscape-works-2026.png" alt="Земляные работы с компактным экскаватором возле городской многоэтажной застройки" loading="lazy" decoding="async"><span class="mega-menu__photo-kicker">НАПРАВЛЕНИЕ 02</span><span class="mega-menu__photo-title">Ландшафтные работы</span><span class="mega-menu__photo-action">Все услуги направления <svg class="mega-menu__external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/><path d="M17 13v6H5V7h6"/></svg></span></a><div class="mega-menu__subcategory-area"><div class="mega-menu__subcategory-heading"><span>Подкатегории</span><span class="mega-menu__subcategory-count">03 раздела</span></div><div class="mega-menu__subcategories"><a class="mega-menu__subcategory" href="/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/" title="Вспашка земли на дачном участке" aria-label="Вспашка земли на дачном участке"><span class="mega-menu__subcategory-label">Вспашка земли на дачном участке</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/landshaftnye-raboty/obustroystvo-gazona/" title="Обустройство газона" aria-label="Обустройство газона"><span class="mega-menu__subcategory-label">Обустройство газона</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/" title="Земляные работы и планировка" aria-label="Земляные работы и планировка"><span class="mega-menu__subcategory-label">Земляные работы и планировка</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></div></div></section><section class="mega-menu__panel" role="tabpanel" id="sg-mobile-mega-panel-3" aria-labelledby="sg-mobile-mega-tab-3" tabindex="0" data-mega-panel="3" hidden><div class="mega-menu__showcase"><a class="mega-menu__photo-card" href="/uslugi/inzhenernye-kommunikatsii/" aria-label="Все услуги: Инженерные коммуникации"><img src="/assets/urban-service-parent-03-engineering-communications-2026.png" alt="Монтаж инженерных и дренажных коммуникаций в траншее городской улицы" loading="lazy" decoding="async"><span class="mega-menu__photo-kicker">НАПРАВЛЕНИЕ 03</span><span class="mega-menu__photo-title">Инженерные коммуникации</span><span class="mega-menu__photo-action">Все услуги направления <svg class="mega-menu__external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/><path d="M17 13v6H5V7h6"/></svg></span></a><div class="mega-menu__subcategory-area"><div class="mega-menu__subcategory-heading"><span>Подкатегории</span><span class="mega-menu__subcategory-count">04 раздела</span></div><div class="mega-menu__subcategories"><a class="mega-menu__subcategory" href="/uslugi/inzhenernye-kommunikatsii/drenazhnye-sistemy/" title="Дренажные системы" aria-label="Дренажные системы"><span class="mega-menu__subcategory-label">Дренажные системы</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/inzhenernye-kommunikatsii/avtomaticheskiy-poliv/" title="Автоматический полив" aria-label="Автоматический полив"><span class="mega-menu__subcategory-label">Автоматический полив</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/inzhenernye-kommunikatsii/livnevaya-kanalizatsiya-i-vodootvedenie/" title="Ливневая канализация и водоотведение" aria-label="Ливневая канализация и водоотведение"><span class="mega-menu__subcategory-label">Ливневая канализация и водоотведение</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/inzhenernye-kommunikatsii/dopolnitelnye-raboty/" title="Дополнительные работы" aria-label="Дополнительные работы"><span class="mega-menu__subcategory-label">Дополнительные работы</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></div></div></section><section class="mega-menu__panel" role="tabpanel" id="sg-mobile-mega-panel-4" aria-labelledby="sg-mobile-mega-tab-4" tabindex="0" data-mega-panel="4" hidden><div class="mega-menu__showcase"><a class="mega-menu__photo-card" href="/uslugi/ozelenenie/" aria-label="Все услуги: Озеленение"><img src="/assets/urban-service-parent-04-greening-2026.png" alt="Озеленение общественной городской территории и посадка уличного дерева" loading="lazy" decoding="async"><span class="mega-menu__photo-kicker">НАПРАВЛЕНИЕ 04</span><span class="mega-menu__photo-title">Озеленение</span><span class="mega-menu__photo-action">Все услуги направления <svg class="mega-menu__external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/><path d="M17 13v6H5V7h6"/></svg></span></a><div class="mega-menu__subcategory-area"><div class="mega-menu__subcategory-heading"><span>Подкатегории</span><span class="mega-menu__subcategory-count">01 раздела</span></div><div class="mega-menu__subcategories"><a class="mega-menu__subcategory" href="/uslugi/ozelenenie/posadka-rasteniy/" title="Посадка растений" aria-label="Посадка растений"><span class="mega-menu__subcategory-label">Посадка растений</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></div></div></section><section class="mega-menu__panel" role="tabpanel" id="sg-mobile-mega-panel-5" aria-labelledby="sg-mobile-mega-tab-5" tabindex="0" data-mega-panel="5" hidden><div class="mega-menu__showcase"><a class="mega-menu__photo-card" href="/uslugi/blagoustroystvo/" aria-label="Все услуги: Благоустройство"><img src="/assets/urban-service-parent-05-site-improvement-2026.png" alt="Укладка тротуарной плитки и бордюров на городской пешеходной территории" loading="lazy" decoding="async"><span class="mega-menu__photo-kicker">НАПРАВЛЕНИЕ 05</span><span class="mega-menu__photo-title">Благоустройство</span><span class="mega-menu__photo-action">Все услуги направления <svg class="mega-menu__external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/><path d="M17 13v6H5V7h6"/></svg></span></a><div class="mega-menu__subcategory-area"><div class="mega-menu__subcategory-heading"><span>Подкатегории</span><span class="mega-menu__subcategory-count">05 раздела</span></div><div class="mega-menu__subcategories"><a class="mega-menu__subcategory" href="/uslugi/blagoustroystvo/moshchenie-i-plitka/" title="Мощение и плитка" aria-label="Мощение и плитка"><span class="mega-menu__subcategory-label">Мощение и плитка</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/" title="Отмостка вокруг дома" aria-label="Отмостка вокруг дома"><span class="mega-menu__subcategory-label">Отмостка вокруг дома</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/blagoustroystvo/parkovki-i-zaezdy/" title="Парковки и заезды" aria-label="Парковки и заезды"><span class="mega-menu__subcategory-label">Парковки и заезды</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/" title="Дорожки и покрытия" aria-label="Дорожки и покрытия"><span class="mega-menu__subcategory-label">Дорожки и покрытия</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/blagoustroystvo/drugie-raboty/" title="Другие работы" aria-label="Другие работы"><span class="mega-menu__subcategory-label">Другие работы</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></div></div></section><section class="mega-menu__panel" role="tabpanel" id="sg-mobile-mega-panel-6" aria-labelledby="sg-mobile-mega-tab-6" tabindex="0" data-mega-panel="6" hidden><div class="mega-menu__showcase"><a class="mega-menu__photo-card" href="/uslugi/uborka-i-raschistka/" aria-label="Все услуги: Уборка и расчистка"><img src="/assets/urban-service-parent-06-cleanup-clearing-2026.png" alt="Уборка и расчистка городской строительной площадки после работ" loading="lazy" decoding="async"><span class="mega-menu__photo-kicker">НАПРАВЛЕНИЕ 06</span><span class="mega-menu__photo-title">Уборка и расчистка</span><span class="mega-menu__photo-action">Все услуги направления <svg class="mega-menu__external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/><path d="M17 13v6H5V7h6"/></svg></span></a><div class="mega-menu__subcategory-area"><div class="mega-menu__subcategory-heading"><span>Подкатегории</span><span class="mega-menu__subcategory-count">05 раздела</span></div><div class="mega-menu__subcategories"><a class="mega-menu__subcategory" href="/uslugi/uborka-i-raschistka/obrezka-derevev-i-kustarnikov/" title="Обрезка деревьев и кустарников" aria-label="Обрезка деревьев и кустарников"><span class="mega-menu__subcategory-label">Обрезка деревьев и кустарников</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/uborka-i-raschistka/korchyovka-i-udalenie-pney/" title="Корчёвка и удаление пней" aria-label="Корчёвка и удаление пней"><span class="mega-menu__subcategory-label">Корчёвка и удаление пней</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/uborka-i-raschistka/udalenie-derevev/" title="Удаление деревьев" aria-label="Удаление деревьев"><span class="mega-menu__subcategory-label">Удаление деревьев</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/uborka-i-raschistka/raschistka-territorii/" title="Расчистка территории" aria-label="Расчистка территории"><span class="mega-menu__subcategory-label">Расчистка территории</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/uborka-i-raschistka/uborka-snega/" title="Уборка снега" aria-label="Уборка снега"><span class="mega-menu__subcategory-label">Уборка снега</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></div></div></section><section class="mega-menu__panel" role="tabpanel" id="sg-mobile-mega-panel-7" aria-labelledby="sg-mobile-mega-tab-7" tabindex="0" data-mega-panel="7" hidden><div class="mega-menu__showcase"><a class="mega-menu__photo-card" href="/uslugi/snos-i-demontazh/" aria-label="Все услуги: Снос и демонтаж"><img src="/assets/urban-service-parent-07-demolition-2026.png" alt="Контролируемый демонтаж строения на городской площадке" loading="lazy" decoding="async"><span class="mega-menu__photo-kicker">НАПРАВЛЕНИЕ 07</span><span class="mega-menu__photo-title">Снос и демонтаж</span><span class="mega-menu__photo-action">Все услуги направления <svg class="mega-menu__external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/><path d="M17 13v6H5V7h6"/></svg></span></a><div class="mega-menu__subcategory-area"><div class="mega-menu__subcategory-heading"><span>Подкатегории</span><span class="mega-menu__subcategory-count">04 раздела</span></div><div class="mega-menu__subcategories"><a class="mega-menu__subcategory" href="/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/" title="Демонтаж домов и сооружений" aria-label="Демонтаж домов и сооружений"><span class="mega-menu__subcategory-label">Демонтаж домов и сооружений</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/snos-i-demontazh/demontazh-fundamenta/" title="Демонтаж фундамента" aria-label="Демонтаж фундамента"><span class="mega-menu__subcategory-label">Демонтаж фундамента</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/snos-i-demontazh/demontazh-zaborov/" title="Демонтаж заборов" aria-label="Демонтаж заборов"><span class="mega-menu__subcategory-label">Демонтаж заборов</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a><a class="mega-menu__subcategory" href="/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/" title="Другие демонтажные работы" aria-label="Другие демонтажные работы"><span class="mega-menu__subcategory-label">Другие демонтажные работы</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></div></div></section><section class="mega-menu__panel" role="tabpanel" id="sg-mobile-mega-panel-8" aria-labelledby="sg-mobile-mega-tab-8" tabindex="0" data-mega-panel="8" hidden><div class="mega-menu__showcase"><a class="mega-menu__photo-card" href="/uslugi/inzhenernyy-zamer/" aria-label="Все услуги: Инженерный замер"><img src="/assets/urban-service-parent-08-engineering-survey-2026.png" alt="Геодезист выполняет инженерные измерения на городской улице" loading="lazy" decoding="async"><span class="mega-menu__photo-kicker">НАПРАВЛЕНИЕ 08</span><span class="mega-menu__photo-title">Инженерный замер</span><span class="mega-menu__photo-action">Все услуги направления <svg class="mega-menu__external" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/><path d="M17 13v6H5V7h6"/></svg></span></a><div class="mega-menu__subcategory-area"><div class="mega-menu__subcategory-heading"><span>Подкатегории</span><span class="mega-menu__subcategory-count">01 раздела</span></div><div class="mega-menu__subcategories"><a class="mega-menu__subcategory" href="/uslugi/inzhenernyy-zamer/geodeziya-i-izmereniya/" title="Геодезия и измерения" aria-label="Геодезия и измерения"><span class="mega-menu__subcategory-label">Геодезия и измерения</span><span class="mega-menu__subcategory-arrow"><svg class="mega-menu__arrow" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12h14"/><path d="m13 6 6 6-6 6"/></svg></span></a></div></div></div></section></div></div><details class="sg-mobile-service-fallback"><summary>Полный список услуг и вложенных подразделов</summary><div class="sg-mobile-service-groups"><details class="sg-mobile-service-group" id="sg-mobile-service-1"><summary>Ландшафтный дизайн</summary><a class="sg-mobile-category-link" href="/uslugi/landshaftnyy-dizayn/">Открыть направление <svg class="sg-mobile-link-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/></svg></a><div class="sg-mobile-service-panel"><section class="sg-mobile-subcategory"><h3><a href="/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/" title="Проектирование ландшафта" aria-label="Проектирование ландшафта">Проект ландшафта</a></h3><ul><li><a href="/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/vertikalnoe-proektirovanie/" data-service-item="Вертикальное проектирование" title="Вертикальное проектирование" aria-label="Вертикальное проектирование">Вертикальная планировка</a></li><li><a href="/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/proektirovanie-avtopoliva/" data-service-item="Проектирование автополива" title="Проектирование автополива" aria-label="Проектирование автополива">Проект автополива</a></li><li><a href="/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/proektirovanie-lesnykh-uchastkov/" data-service-item="Проектирование лесных участков" title="Проектирование лесных участков" aria-label="Проектирование лесных участков">Проект лесного участка</a></li><li><a href="/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/eskiznyy-proekt/" data-service-item="Эскизный проект">Эскизный проект</a></li><li><a href="/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/generalnyy-plan/" data-service-item="Генеральный план">Генеральный план</a></li><li><a href="/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/proektirovanie-podpornykh-stenok/" data-service-item="Проектирование подпорных стенок" title="Проектирование подпорных стенок" aria-label="Проектирование подпорных стенок">Проект подпорных стен</a></li><li><a href="/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/landshaftnoe-osveshchenie/" data-service-item="Ландшафтное освещение">Ландшафтное освещение</a></li><li><a href="/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/plan-pokrytiy/" data-service-item="План покрытий">План покрытий</a></li><li><a href="/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/topograficheskaya-syomka/" data-service-item="Топографическая съёмка">Топографическая съёмка</a></li><li><a href="/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/landshaftnyy-arkhitektor/" data-service-item="Ландшафтный архитектор">Ландшафтный архитектор</a></li><li><a href="/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/proektirovanie-livnevoy-kanalizatsii/" data-service-item="Проектирование ливневой канализации" title="Проектирование ливневой канализации" aria-label="Проектирование ливневой канализации">Проект ливневки</a></li><li><a href="/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/dendroplan/" data-service-item="Дендроплан">Дендроплан</a></li><li><a href="/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/proektirovanie-malykh-arkhitekturnykh-form/" data-service-item="Проектирование малых архитектурных форм" title="Проектирование малых архитектурных форм" aria-label="Проектирование малых архитектурных форм">Проект МАФ</a></li><li><a href="/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/geoplastika/" data-service-item="Геопластика">Геопластика</a></li><li><a href="/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/3d-vizualizatsiya/" data-service-item="3D-визуализация">3D-визуализация</a></li><li><a href="/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/proektirovanie-drenazhnykh-sistem/" data-service-item="Проектирование дренажных систем" title="Проектирование дренажных систем" aria-label="Проектирование дренажных систем">Проект дренажа</a></li><li><a href="/uslugi/landshaftnyy-dizayn/proektirovanie-landshafta/tekhnicheskiy-proekt-blagoustroystva-uchastka/" data-service-item="Технический проект благоустройства участка" title="Технический проект благоустройства участка" aria-label="Технический проект благоустройства участка">Техпроект благоустройства</a></li></ul></section><section class="sg-mobile-subcategory"><h3><a href="/uslugi/landshaftnyy-dizayn/drugie-uslugi/">Другие услуги</a></h3><ul><li><a href="/uslugi/landshaftnyy-dizayn/drugie-uslugi/tseny-na-landshaftnyy-dizayn/" data-service-item="Цены на ландшафтный дизайн" title="Цены на ландшафтный дизайн" aria-label="Цены на ландшафтный дизайн">Цены на дизайн</a></li><li><a href="/uslugi/landshaftnyy-dizayn/drugie-uslugi/landshaftnoe-osveshchenie-uchastka/" data-service-item="Ландшафтное освещение участка" title="Ландшафтное освещение участка" aria-label="Ландшафтное освещение участка">Освещение участка</a></li></ul></section></div></details><details class="sg-mobile-service-group" id="sg-mobile-service-2"><summary>Ландшафтные работы</summary><a class="sg-mobile-category-link" href="/uslugi/landshaftnye-raboty/">Открыть направление <svg class="sg-mobile-link-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/></svg></a><div class="sg-mobile-service-panel"><section class="sg-mobile-subcategory"><h3><a href="/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/" title="Вспашка земли на дачном участке" aria-label="Вспашка земли на дачном участке">Вспашка участка</a></h3><ul><li><a href="/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/vspashka-zemli-traktorom/" data-service-item="Вспашка земли трактором">Вспашка земли трактором</a></li><li><a href="/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/vspashka-zemli-mini-traktorom/" data-service-item="Вспашка земли мини-трактором" title="Вспашка земли мини-трактором" aria-label="Вспашка земли мини-трактором">Вспашка мини-трактором</a></li><li><a href="/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/vspashka-uchastka-pod-gazon/" data-service-item="Вспашка участка под газон" title="Вспашка участка под газон" aria-label="Вспашка участка под газон">Вспашка под газон</a></li><li><a href="/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/vspashka-pod-ogorod/" data-service-item="Вспашка под огород">Вспашка под огород</a></li><li><a href="/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/vspashka-s-vyravnivaniem-zemli/" data-service-item="Вспашка с выравниванием земли" title="Вспашка с выравниванием земли" aria-label="Вспашка с выравниванием земли">Вспашка и выравнивание</a></li><li><a href="/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/kultivatsiya-zemli/" data-service-item="Культивация земли">Культивация земли</a></li><li><a href="/uslugi/landshaftnye-raboty/vspashka-zemli-na-dachnom-uchastke/vspashka-zemli-motoblokom/" data-service-item="Вспашка земли мотоблоком">Вспашка земли мотоблоком</a></li></ul></section><section class="sg-mobile-subcategory"><h3><a href="/uslugi/landshaftnye-raboty/obustroystvo-gazona/">Обустройство газона</a></h3><ul><li><a href="/uslugi/landshaftnye-raboty/obustroystvo-gazona/ustroystvo-posevnogo-gazona/" data-service-item="Устройство посевного газона" title="Устройство посевного газона" aria-label="Устройство посевного газона">Посевной газон</a></li><li><a href="/uslugi/landshaftnye-raboty/obustroystvo-gazona/ukladka-rulonnogo-gazona/" data-service-item="Укладка рулонного газона">Укладка рулонного газона</a></li><li><a href="/uslugi/landshaftnye-raboty/obustroystvo-gazona/ukhod-za-gazonom/" data-service-item="Уход за газоном">Уход за газоном</a></li><li><a href="/uslugi/landshaftnye-raboty/obustroystvo-gazona/gazon-pod-klyuch/" data-service-item="Газон под ключ">Газон под ключ</a></li></ul></section><section class="sg-mobile-subcategory"><h3><a href="/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/" title="Земляные работы и планировка" aria-label="Земляные работы и планировка">Планировка участка</a></h3><ul><li><a href="/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/podnyatie-zemelnogo-uchastka/" data-service-item="Поднятие земельного участка" title="Поднятие земельного участка" aria-label="Поднятие земельного участка">Поднятие участка</a></li><li><a href="/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/otsypka-uchastka-gruntom/" data-service-item="Отсыпка участка грунтом">Отсыпка участка грунтом</a></li><li><a href="/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/rulonnyy-gazon/" data-service-item="Рулонный газон">Рулонный газон</a></li><li><a href="/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/vyravnivanie-uchastka/" data-service-item="Выравнивание участка">Выравнивание участка</a></li><li><a href="/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/vyravnivanie-zemli-motoblokom/" data-service-item="Выравнивание земли мотоблоком" title="Выравнивание земли мотоблоком" aria-label="Выравнивание земли мотоблоком">Выравнивание мотоблоком</a></li><li><a href="/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/vyravnivanie-uchastka-traktorom/" data-service-item="Выравнивание участка трактором" title="Выравнивание участка трактором" aria-label="Выравнивание участка трактором">Выравнивание трактором</a></li><li><a href="/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/tseny-na-vyravnivanie-uchastka/" data-service-item="Цены на выравнивание участка" title="Цены на выравнивание участка" aria-label="Цены на выравнивание участка">Цена выравнивания</a></li><li><a href="/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/kopka-transhei/" data-service-item="Копка траншеи">Копка траншеи</a></li><li><a href="/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/zemlyanye-raboty-vruchnuyu/" data-service-item="Земляные работы вручную">Земляные работы вручную</a></li><li><a href="/uslugi/landshaftnye-raboty/zemlyanye-raboty-i-planirovka/podgotovka-pochvy-pod-gazon/" data-service-item="Подготовка почвы под газон" title="Подготовка почвы под газон" aria-label="Подготовка почвы под газон">Подготовка почвы</a></li></ul></section></div></details><details class="sg-mobile-service-group" id="sg-mobile-service-3"><summary>Инженерные коммуникации</summary><a class="sg-mobile-category-link" href="/uslugi/inzhenernye-kommunikatsii/">Открыть направление <svg class="sg-mobile-link-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/></svg></a><div class="sg-mobile-service-panel"><section class="sg-mobile-subcategory"><h3><a href="/uslugi/inzhenernye-kommunikatsii/drenazhnye-sistemy/">Дренажные системы</a></h3><ul><li><a href="/uslugi/inzhenernye-kommunikatsii/drenazhnye-sistemy/ustroystvo-drenazha/" data-service-item="Устройство дренажа">Устройство дренажа</a></li><li><a href="/uslugi/inzhenernye-kommunikatsii/drenazhnye-sistemy/drenazh-vokrug-doma/" data-service-item="Дренаж вокруг дома">Дренаж вокруг дома</a></li><li><a href="/uslugi/inzhenernye-kommunikatsii/drenazhnye-sistemy/osushenie-uchastka/" data-service-item="Осушение участка">Осушение участка</a></li><li><a href="/uslugi/inzhenernye-kommunikatsii/drenazhnye-sistemy/drenazh-fundamenta/" data-service-item="Дренаж фундамента">Дренаж фундамента</a></li><li><a href="/uslugi/inzhenernye-kommunikatsii/drenazhnye-sistemy/koltsevoy-drenazh-vokrug-doma/" data-service-item="Кольцевой дренаж вокруг дома" title="Кольцевой дренаж вокруг дома" aria-label="Кольцевой дренаж вокруг дома">Кольцевой дренаж</a></li></ul></section><section class="sg-mobile-subcategory"><h3><a href="/uslugi/inzhenernye-kommunikatsii/avtomaticheskiy-poliv/">Автоматический полив</a></h3><ul><li><a href="/uslugi/inzhenernye-kommunikatsii/avtomaticheskiy-poliv/montazh-sistemy-avtopoliva/" data-service-item="Монтаж системы автополива" title="Монтаж системы автополива" aria-label="Монтаж системы автополива">Монтаж автополива</a></li><li><a href="/uslugi/inzhenernye-kommunikatsii/avtomaticheskiy-poliv/avtopoliv-gazona/" data-service-item="Автополив газона">Автополив газона</a></li></ul></section><section class="sg-mobile-subcategory"><h3><a href="/uslugi/inzhenernye-kommunikatsii/livnevaya-kanalizatsiya-i-vodootvedenie/" title="Ливневая канализация и водоотведение" aria-label="Ливневая канализация и водоотведение">Ливневая канализация</a></h3><ul><li><a href="/uslugi/inzhenernye-kommunikatsii/livnevaya-kanalizatsiya-i-vodootvedenie/montazh-livnevoy-kanalizatsii/" data-service-item="Монтаж ливневой канализации" title="Монтаж ливневой канализации" aria-label="Монтаж ливневой канализации">Монтаж ливневки</a></li><li><a href="/uslugi/inzhenernye-kommunikatsii/livnevaya-kanalizatsiya-i-vodootvedenie/montazh-vodostokov/" data-service-item="Монтаж водостоков">Монтаж водостоков</a></li><li><a href="/uslugi/inzhenernye-kommunikatsii/livnevaya-kanalizatsiya-i-vodootvedenie/montazh-vodootvodnykh-lotkov/" data-service-item="Монтаж водоотводных лотков" title="Монтаж водоотводных лотков" aria-label="Монтаж водоотводных лотков">Водоотводные лотки</a></li><li><a href="/uslugi/inzhenernye-kommunikatsii/livnevaya-kanalizatsiya-i-vodootvedenie/obustroystvo-kanavy/" data-service-item="Обустройство канавы">Обустройство канавы</a></li></ul></section><section class="sg-mobile-subcategory"><h3><a href="/uslugi/inzhenernye-kommunikatsii/dopolnitelnye-raboty/">Дополнительные работы</a></h3><ul><li><a href="/uslugi/inzhenernye-kommunikatsii/dopolnitelnye-raboty/novogodnee-osveshchenie-zagorodnogo-doma/" data-service-item="Новогоднее освещение загородного дома" title="Новогоднее освещение загородного дома" aria-label="Новогоднее освещение загородного дома">Новогоднее освещение</a></li></ul></section></div></details><details class="sg-mobile-service-group" id="sg-mobile-service-4"><summary>Озеленение</summary><a class="sg-mobile-category-link" href="/uslugi/ozelenenie/">Открыть направление <svg class="sg-mobile-link-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/></svg></a><div class="sg-mobile-service-panel"><section class="sg-mobile-subcategory"><h3><a href="/uslugi/ozelenenie/posadka-rasteniy/">Посадка растений</a></h3><ul><li><a href="/uslugi/ozelenenie/posadka-rasteniy/posadka-derevev/" data-service-item="Посадка деревьев">Посадка деревьев</a></li><li><a href="/uslugi/ozelenenie/posadka-rasteniy/posadka-krupnomerov/" data-service-item="Посадка крупномеров">Посадка крупномеров</a></li><li><a href="/uslugi/ozelenenie/posadka-rasteniy/posadka-khvoynykh-rasteniy/" data-service-item="Посадка хвойных растений">Посадка хвойных растений</a></li></ul></section></div></details><details class="sg-mobile-service-group" id="sg-mobile-service-5"><summary>Благоустройство</summary><a class="sg-mobile-category-link" href="/uslugi/blagoustroystvo/">Открыть направление <svg class="sg-mobile-link-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/></svg></a><div class="sg-mobile-service-panel"><section class="sg-mobile-subcategory"><h3><a href="/uslugi/blagoustroystvo/moshchenie-i-plitka/">Мощение и плитка</a></h3><ul><li><a href="/uslugi/blagoustroystvo/moshchenie-i-plitka/moshchenie-trotuarnoy-plitki/" data-service-item="Мощение тротуарной плитки" title="Мощение тротуарной плитки" aria-label="Мощение тротуарной плитки">Мощение плитки</a></li><li><a href="/uslugi/blagoustroystvo/moshchenie-i-plitka/ukladka-trotuarnoy-plitki-na-gotovoe-osnovanie/" data-service-item="Укладка тротуарной плитки на готовое основание" title="Укладка тротуарной плитки на готовое основание" aria-label="Укладка тротуарной плитки на готовое основание">Плитка на готовом основании</a></li><li><a href="/uslugi/blagoustroystvo/moshchenie-i-plitka/moshchenie-dorozhek-s-ustroystvom-peschanogo-osnovaniya/" data-service-item="Мощение дорожек с устройством песчаного основания" title="Мощение дорожек с устройством песчаного основания" aria-label="Мощение дорожек с устройством песчаного основания">Дорожки на песчаном основании</a></li><li><a href="/uslugi/blagoustroystvo/moshchenie-i-plitka/ukladka-plitki-s-nezhyostkim-osnovaniem/" data-service-item="Укладка плитки с нежёстким основанием" title="Укладка плитки с нежёстким основанием" aria-label="Укладка плитки с нежёстким основанием">Плитка на мягком основании</a></li><li><a href="/uslugi/blagoustroystvo/moshchenie-i-plitka/ukladka-trotuarnoy-plitki-na-betonnoe-osnovanie/" data-service-item="Укладка тротуарной плитки на бетонное основание" title="Укладка тротуарной плитки на бетонное основание" aria-label="Укладка тротуарной плитки на бетонное основание">Плитка на бетоне</a></li><li><a href="/uslugi/blagoustroystvo/moshchenie-i-plitka/moshchenie-parkovki-s-podgotovkoy-kapitalnogo-osnovaniya/" data-service-item="Мощение парковки с подготовкой капитального основания" title="Мощение парковки с подготовкой капитального основания" aria-label="Мощение парковки с подготовкой капитального основания">Парковка на прочном основании</a></li><li><a href="/uslugi/blagoustroystvo/moshchenie-i-plitka/ukladka-bordyurnogo-kamnya/" data-service-item="Укладка бордюрного камня">Укладка бордюрного камня</a></li><li><a href="/uslugi/blagoustroystvo/moshchenie-i-plitka/ukladka-dorozhnogo-bordyura/" data-service-item="Укладка дорожного бордюра" title="Укладка дорожного бордюра" aria-label="Укладка дорожного бордюра">Укладка бордюра</a></li><li><a href="/uslugi/blagoustroystvo/moshchenie-i-plitka/tsena-ukladki-trotuarnoy-plitki-za-m2/" data-service-item="Цена укладки тротуарной плитки за м²" title="Цена укладки тротуарной плитки за м²" aria-label="Цена укладки тротуарной плитки за м²">Цена укладки плитки</a></li></ul></section><section class="sg-mobile-subcategory"><h3><a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/">Отмостка вокруг дома</a></h3><ul><li><a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/shcheben-i-graviy/" data-service-item="Щебень и гравий">Щебень и гравий</a></li><li><a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/betonnaya-otmostka/" data-service-item="Бетонная отмостка">Бетонная отмостка</a></li><li><a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/ustroystvo-uteplyonnoy-otmostki/" data-service-item="Устройство утеплённой отмостки" title="Устройство утеплённой отмостки" aria-label="Устройство утеплённой отмостки">Утеплённая отмостка</a></li><li><a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/otmostka-iz-trotuarnoy-plitki/" data-service-item="Отмостка из тротуарной плитки" title="Отмостка из тротуарной плитки" aria-label="Отмостка из тротуарной плитки">Отмостка из плитки</a></li><li><a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/otmostka-vokrug-lentochnogo-fundamenta/" data-service-item="Отмостка вокруг ленточного фундамента" title="Отмостка вокруг ленточного фундамента" aria-label="Отмостка вокруг ленточного фундамента">Отмостка у ленты</a></li><li><a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/otmostka-vokrug-plity-fundamenta/" data-service-item="Отмостка вокруг плиты фундамента" title="Отмостка вокруг плиты фундамента" aria-label="Отмостка вокруг плиты фундамента">Отмостка у плиты</a></li><li><a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/otmostka-vokrug-svayno-vintovogo-fundamenta/" data-service-item="Отмостка вокруг свайно-винтового фундамента" title="Отмостка вокруг свайно-винтового фундамента" aria-label="Отмостка вокруг свайно-винтового фундамента">Отмостка у свайного фундамента</a></li><li><a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/otmostka-vokrug-tsokolnogo-etazha/" data-service-item="Отмостка вокруг цокольного этажа" title="Отмостка вокруг цокольного этажа" aria-label="Отмостка вокруг цокольного этажа">Отмостка у цоколя</a></li><li><a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/myagkaya-otmostka-vokrug-doma/" data-service-item="Мягкая отмостка вокруг дома" title="Мягкая отмостка вокруг дома" aria-label="Мягкая отмостка вокруг дома">Мягкая отмостка</a></li></ul></section><section class="sg-mobile-subcategory"><h3><a href="/uslugi/blagoustroystvo/parkovki-i-zaezdy/">Парковки и заезды</a></h3><ul><li><a href="/uslugi/blagoustroystvo/parkovki-i-zaezdy/parkovka-pod-mashinu/" data-service-item="Парковка под машину">Парковка под машину</a></li><li><a href="/uslugi/blagoustroystvo/parkovki-i-zaezdy/parkovka-iz-bu-dorozhnykh-plit/" data-service-item="Парковка из б/у дорожных плит" title="Парковка из б/у дорожных плит" aria-label="Парковка из б/у дорожных плит">Парковка из дорожных плит</a></li><li><a href="/uslugi/blagoustroystvo/parkovki-i-zaezdy/stoyanka-iz-shchebnya/" data-service-item="Стоянка из щебня">Стоянка из щебня</a></li><li><a href="/uslugi/blagoustroystvo/parkovki-i-zaezdy/parkovka-iz-betona/" data-service-item="Парковка из бетона">Парковка из бетона</a></li><li><a href="/uslugi/blagoustroystvo/parkovki-i-zaezdy/ploshchadka-pod-avtomobil-iz-trotuarnoy-plitki/" data-service-item="Площадка под автомобиль из тротуарной плитки" title="Площадка под автомобиль из тротуарной плитки" aria-label="Площадка под автомобиль из тротуарной плитки">Площадка из плитки</a></li><li><a href="/uslugi/blagoustroystvo/parkovki-i-zaezdy/ekoparkovka-iz-gazonnoy-reshyotki/" data-service-item="Экопарковка из газонной решётки" title="Экопарковка из газонной решётки" aria-label="Экопарковка из газонной решётки">Экопарковка</a></li><li><a href="/uslugi/blagoustroystvo/parkovki-i-zaezdy/ustroystvo-zaezda-na-uchastok/" data-service-item="Устройство заезда на участок" title="Устройство заезда на участок" aria-label="Устройство заезда на участок">Заезд на участок</a></li></ul></section><section class="sg-mobile-subcategory"><h3><a href="/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/">Дорожки и покрытия</a></h3><ul><li><a href="/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/ukladka-dorozhek-na-dache/" data-service-item="Укладка дорожек на даче">Укладка дорожек на даче</a></li><li><a href="/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/dorozhki-iz-shchebnya/" data-service-item="Дорожки из щебня">Дорожки из щебня</a></li><li><a href="/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/dorozhki-iz-spilov-dereva/" data-service-item="Дорожки из спилов дерева">Дорожки из спилов дерева</a></li><li><a href="/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/dorozhki-iz-betona/" data-service-item="Дорожки из бетона">Дорожки из бетона</a></li><li><a href="/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/dorozhki-iz-dosok/" data-service-item="Дорожки из досок">Дорожки из досок</a></li><li><a href="/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/sadovye-dorozhki-iz-bruschatki/" data-service-item="Садовые дорожки из брусчатки" title="Садовые дорожки из брусчатки" aria-label="Садовые дорожки из брусчатки">Дорожки из брусчатки</a></li><li><a href="/uslugi/blagoustroystvo/dorozhki-i-pokrytiya/ukladka-dorozhek-iz-plitki/" data-service-item="Укладка дорожек из плитки" title="Укладка дорожек из плитки" aria-label="Укладка дорожек из плитки">Дорожки из плитки</a></li></ul></section><section class="sg-mobile-subcategory"><h3><a href="/uslugi/blagoustroystvo/drugie-raboty/">Другие работы</a></h3><ul><li><a href="/uslugi/blagoustroystvo/drugie-raboty/ustanovka-zaborov-pod-klyuch/" data-service-item="Установка заборов под ключ" title="Установка заборов под ключ" aria-label="Установка заборов под ключ">Забор под ключ</a></li><li><a href="/uslugi/blagoustroystvo/drugie-raboty/zabory-iz-profnastila/" data-service-item="Заборы из профнастила">Заборы из профнастила</a></li><li><a href="/uslugi/blagoustroystvo/drugie-raboty/kirpichnye-zabory/" data-service-item="Кирпичные заборы">Кирпичные заборы</a></li><li><a href="/uslugi/blagoustroystvo/drugie-raboty/zabory-iz-metallicheskogo-shtaketnika/" data-service-item="Заборы из металлического штакетника" title="Заборы из металлического штакетника" aria-label="Заборы из металлического штакетника">Металлический штакетник</a></li><li><a href="/uslugi/blagoustroystvo/drugie-raboty/ukladka-prirodnogo-kamnya/" data-service-item="Укладка природного камня">Укладка природного камня</a></li><li><a href="/uslugi/blagoustroystvo/drugie-raboty/ukladka-plitnyaka/" data-service-item="Укладка плитняка">Укладка плитняка</a></li><li><a href="/uslugi/blagoustroystvo/drugie-raboty/ukladka-trotuarnoy-bruschatki/" data-service-item="Укладка тротуарной брусчатки" title="Укладка тротуарной брусчатки" aria-label="Укладка тротуарной брусчатки">Тротуарная брусчатка</a></li><li><a href="/uslugi/blagoustroystvo/drugie-raboty/ukladka-granitnoy-bruschatki/" data-service-item="Укладка гранитной брусчатки" title="Укладка гранитной брусчатки" aria-label="Укладка гранитной брусчатки">Гранитная брусчатка</a></li><li><a href="/uslugi/blagoustroystvo/drugie-raboty/ustroystvo-podpornykh-stenok/" data-service-item="Устройство подпорных стенок" title="Устройство подпорных стенок" aria-label="Устройство подпорных стенок">Подпорные стенки</a></li><li><a href="/uslugi/blagoustroystvo/drugie-raboty/monolitnyy-fundament/" data-service-item="Монолитный фундамент">Монолитный фундамент</a></li><li><a href="/uslugi/blagoustroystvo/drugie-raboty/fundamentnaya-plita-pod-garazh/" data-service-item="Фундаментная плита под гараж" title="Фундаментная плита под гараж" aria-label="Фундаментная плита под гараж">Плита под гараж</a></li><li><a href="/uslugi/blagoustroystvo/drugie-raboty/uteplenie-fundamenta-doma/" data-service-item="Утепление фундамента дома" title="Утепление фундамента дома" aria-label="Утепление фундамента дома">Утепление фундамента</a></li><li><a href="/uslugi/blagoustroystvo/drugie-raboty/ukladka-georeshyotki/" data-service-item="Укладка георешётки">Укладка георешётки</a></li><li><a href="/uslugi/blagoustroystvo/drugie-raboty/ukreplenie-otkosov/" data-service-item="Укрепление откосов">Укрепление откосов</a></li><li><a href="/uslugi/blagoustroystvo/drugie-raboty/tseny-na-blagoustroystvo/" data-service-item="Цены на благоустройство">Цены на благоустройство</a></li></ul></section></div></details><details class="sg-mobile-service-group" id="sg-mobile-service-6"><summary>Уборка и расчистка</summary><a class="sg-mobile-category-link" href="/uslugi/uborka-i-raschistka/">Открыть направление <svg class="sg-mobile-link-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/></svg></a><div class="sg-mobile-service-panel"><section class="sg-mobile-subcategory"><h3><a href="/uslugi/uborka-i-raschistka/obrezka-derevev-i-kustarnikov/" title="Обрезка деревьев и кустарников" aria-label="Обрезка деревьев и кустарников">Обрезка деревьев</a></h3><ul><li><a href="/uslugi/uborka-i-raschistka/obrezka-derevev-i-kustarnikov/obrezka-plodovykh-derevev/" data-service-item="Обрезка плодовых деревьев" title="Обрезка плодовых деревьев" aria-label="Обрезка плодовых деревьев">Обрезка плодовых</a></li><li><a href="/uslugi/uborka-i-raschistka/obrezka-derevev-i-kustarnikov/obrezka-yablon/" data-service-item="Обрезка яблонь">Обрезка яблонь</a></li><li><a href="/uslugi/uborka-i-raschistka/obrezka-derevev-i-kustarnikov/obrezka-grush/" data-service-item="Обрезка груш">Обрезка груш</a></li><li><a href="/uslugi/uborka-i-raschistka/obrezka-derevev-i-kustarnikov/obrezka-sliv/" data-service-item="Обрезка слив">Обрезка слив</a></li><li><a href="/uslugi/uborka-i-raschistka/obrezka-derevev-i-kustarnikov/obrezka-yagodnykh-kustarnikov/" data-service-item="Обрезка ягодных кустарников" title="Обрезка ягодных кустарников" aria-label="Обрезка ягодных кустарников">Обрезка ягодных</a></li><li><a href="/uslugi/uborka-i-raschistka/obrezka-derevev-i-kustarnikov/obrezka-derevev/" data-service-item="Обрезка деревьев">Обрезка деревьев</a></li></ul></section><section class="sg-mobile-subcategory"><h3><a href="/uslugi/uborka-i-raschistka/korchyovka-i-udalenie-pney/" title="Корчёвка и удаление пней" aria-label="Корчёвка и удаление пней">Корчёвка пней</a></h3><ul><li><a href="/uslugi/uborka-i-raschistka/korchyovka-i-udalenie-pney/korchyovka-pney-ekskavatorom/" data-service-item="Корчёвка пней экскаватором" title="Корчёвка пней экскаватором" aria-label="Корчёвка пней экскаватором">Корчёвка экскаватором</a></li><li><a href="/uslugi/uborka-i-raschistka/korchyovka-i-udalenie-pney/udalenie-korney-pney/" data-service-item="Удаление корней пней">Удаление корней пней</a></li><li><a href="/uslugi/uborka-i-raschistka/korchyovka-i-udalenie-pney/udalenie-pney-drobleniem/" data-service-item="Удаление пней дроблением">Удаление пней дроблением</a></li><li><a href="/uslugi/uborka-i-raschistka/korchyovka-i-udalenie-pney/khimicheskoe-udalenie-pney/" data-service-item="Химическое удаление пней">Химическое удаление пней</a></li><li><a href="/uslugi/uborka-i-raschistka/korchyovka-i-udalenie-pney/frezerovanie-pney/" data-service-item="Фрезерование пней">Фрезерование пней</a></li></ul></section><section class="sg-mobile-subcategory"><h3><a href="/uslugi/uborka-i-raschistka/udalenie-derevev/">Удаление деревьев</a></h3><ul><li><a href="/uslugi/uborka-i-raschistka/udalenie-derevev/spil-derevev/" data-service-item="Спил деревьев">Спил деревьев</a></li><li><a href="/uslugi/uborka-i-raschistka/udalenie-derevev/valka-derevev/" data-service-item="Валка деревьев">Валка деревьев</a></li><li><a href="/uslugi/uborka-i-raschistka/udalenie-derevev/vyvoz-spilennykh-derevev/" data-service-item="Вывоз спиленных деревьев">Вывоз спиленных деревьев</a></li><li><a href="/uslugi/uborka-i-raschistka/udalenie-derevev/vyrubka-derevev/" data-service-item="Вырубка деревьев">Вырубка деревьев</a></li></ul></section><section class="sg-mobile-subcategory"><h3><a href="/uslugi/uborka-i-raschistka/raschistka-territorii/">Расчистка территории</a></h3><ul><li><a href="/uslugi/uborka-i-raschistka/raschistka-territorii/uborka-i-raschistka-uchastka/" data-service-item="Уборка и расчистка участка" title="Уборка и расчистка участка" aria-label="Уборка и расчистка участка">Расчистка участка</a></li><li><a href="/uslugi/uborka-i-raschistka/raschistka-territorii/tseny-na-raschistku-uchastka/" data-service-item="Цены на расчистку участка" title="Цены на расчистку участка" aria-label="Цены на расчистку участка">Цена расчистки</a></li><li><a href="/uslugi/uborka-i-raschistka/raschistka-territorii/pokos-travy/" data-service-item="Покос травы">Покос травы</a></li><li><a href="/uslugi/uborka-i-raschistka/raschistka-territorii/pokos-travy-trimmerom/" data-service-item="Покос травы триммером">Покос травы триммером</a></li><li><a href="/uslugi/uborka-i-raschistka/raschistka-territorii/raskorchyovka-uchastka/" data-service-item="Раскорчёвка участка">Раскорчёвка участка</a></li><li><a href="/uslugi/uborka-i-raschistka/raschistka-territorii/vyrubka-kustarnikov/" data-service-item="Вырубка кустарников">Вырубка кустарников</a></li><li><a href="/uslugi/uborka-i-raschistka/raschistka-territorii/izmelchenie-vetok-v-shchepu/" data-service-item="Измельчение веток в щепу">Измельчение веток в щепу</a></li><li><a href="/uslugi/uborka-i-raschistka/raschistka-territorii/vyvoz-musora-s-dachnogo-uchastka/" data-service-item="Вывоз мусора с дачного участка" title="Вывоз мусора с дачного участка" aria-label="Вывоз мусора с дачного участка">Вывоз мусора с участка</a></li></ul></section><section class="sg-mobile-subcategory"><h3><a href="/uslugi/uborka-i-raschistka/uborka-snega/">Уборка снега</a></h3><ul><li><a href="/uslugi/uborka-i-raschistka/uborka-snega/uborka-snega-na-uchastke/" data-service-item="Уборка снега на участке">Уборка снега на участке</a></li><li><a href="/uslugi/uborka-i-raschistka/uborka-snega/uborka-snega-vruchnuyu/" data-service-item="Уборка снега вручную">Уборка снега вручную</a></li><li><a href="/uslugi/uborka-i-raschistka/uborka-snega/uborka-snega-v-snt/" data-service-item="Уборка снега в СНТ">Уборка снега в СНТ</a></li><li><a href="/uslugi/uborka-i-raschistka/uborka-snega/uborka-snega-traktorom/" data-service-item="Уборка снега трактором">Уборка снега трактором</a></li><li><a href="/uslugi/uborka-i-raschistka/uborka-snega/uborka-snega-motoblokom/" data-service-item="Уборка снега мотоблоком">Уборка снега мотоблоком</a></li></ul></section></div></details><details class="sg-mobile-service-group" id="sg-mobile-service-7"><summary>Снос и демонтаж</summary><a class="sg-mobile-category-link" href="/uslugi/snos-i-demontazh/">Открыть направление <svg class="sg-mobile-link-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/></svg></a><div class="sg-mobile-service-panel"><section class="sg-mobile-subcategory"><h3><a href="/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/" title="Демонтаж домов и сооружений" aria-label="Демонтаж домов и сооружений">Демонтаж домов</a></h3><ul><li><a href="/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/snos-starykh-domov/" data-service-item="Снос старых домов">Снос старых домов</a></li><li><a href="/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/demontazh-shchitovykh-domov/" data-service-item="Демонтаж щитовых домов">Демонтаж щитовых домов</a></li><li><a href="/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/snos-chastnykh-domov/" data-service-item="Снос частных домов">Снос частных домов</a></li><li><a href="/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/demontazh-kirpichnykh-domov/" data-service-item="Демонтаж кирпичных домов">Демонтаж кирпичных домов</a></li><li><a href="/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/demontazh-karkasnykh-domov/" data-service-item="Демонтаж каркасных домов">Демонтаж каркасных домов</a></li><li><a href="/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/snos-zdaniy-i-sooruzheniy/" data-service-item="Снос зданий и сооружений">Снос зданий и сооружений</a></li><li><a href="/uslugi/snos-i-demontazh/demontazh-domov-i-sooruzheniy/demontazhnye-raboty-zimoy/" data-service-item="Демонтажные работы зимой">Демонтажные работы зимой</a></li></ul></section><section class="sg-mobile-subcategory"><h3><a href="/uslugi/snos-i-demontazh/demontazh-fundamenta/">Демонтаж фундамента</a></h3><ul><li><a href="/uslugi/snos-i-demontazh/demontazh-fundamenta/sposoby-demontazha-fundamenta/" data-service-item="Способы демонтажа фундамента" title="Способы демонтажа фундамента" aria-label="Способы демонтажа фундамента">Демонтаж фундамента</a></li><li><a href="/uslugi/snos-i-demontazh/demontazh-fundamenta/demontazh-betonnogo-fundamenta/" data-service-item="Демонтаж бетонного фундамента" title="Демонтаж бетонного фундамента" aria-label="Демонтаж бетонного фундамента">Демонтаж бетона</a></li><li><a href="/uslugi/snos-i-demontazh/demontazh-fundamenta/demontazh-lentochnogo-fundamenta/" data-service-item="Демонтаж ленточного фундамента" title="Демонтаж ленточного фундамента" aria-label="Демонтаж ленточного фундамента">Демонтаж ленты</a></li><li><a href="/uslugi/snos-i-demontazh/demontazh-fundamenta/demontazh-kirpichnogo-fundamenta/" data-service-item="Демонтаж кирпичного фундамента" title="Демонтаж кирпичного фундамента" aria-label="Демонтаж кирпичного фундамента">Кирпичный фундамент</a></li></ul></section><section class="sg-mobile-subcategory"><h3><a href="/uslugi/snos-i-demontazh/demontazh-zaborov/">Демонтаж заборов</a></h3><ul><li><a href="/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-zabora-iz-setki-rabitsy/" data-service-item="Демонтаж забора из сетки рабицы" title="Демонтаж забора из сетки рабицы" aria-label="Демонтаж забора из сетки рабицы">Демонтаж сетки рабицы</a></li><li><a href="/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-metallicheskogo-shtaketnika/" data-service-item="Демонтаж металлического штакетника" title="Демонтаж металлического штакетника" aria-label="Демонтаж металлического штакетника">Демонтаж штакетника</a></li><li><a href="/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-zhelezobetonnogo-zabora/" data-service-item="Демонтаж железобетонного забора" title="Демонтаж железобетонного забора" aria-label="Демонтаж железобетонного забора">Демонтаж ж/б забора</a></li><li><a href="/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-kirpichnogo-zabora/" data-service-item="Демонтаж кирпичного забора" title="Демонтаж кирпичного забора" aria-label="Демонтаж кирпичного забора">Кирпичный забор</a></li><li><a href="/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-zabora-iz-proflista/" data-service-item="Демонтаж забора из профлиста" title="Демонтаж забора из профлиста" aria-label="Демонтаж забора из профлиста">Демонтаж профлиста</a></li><li><a href="/uslugi/snos-i-demontazh/demontazh-zaborov/demontazh-derevyannogo-zabora/" data-service-item="Демонтаж деревянного забора" title="Демонтаж деревянного забора" aria-label="Демонтаж деревянного забора">Деревянный забор</a></li></ul></section><section class="sg-mobile-subcategory"><h3><a href="/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/" title="Другие демонтажные работы" aria-label="Другие демонтажные работы">Другой демонтаж</a></h3><ul><li><a href="/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/snos-dachnykh-domov/" data-service-item="Снос дачных домов">Снос дачных домов</a></li><li><a href="/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/razbor-derevyannykh-domov/" data-service-item="Разбор деревянных домов">Разбор деревянных домов</a></li><li><a href="/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/razbor-sgorevshikh-domov/" data-service-item="Разбор сгоревших домов">Разбор сгоревших домов</a></li><li><a href="/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/demontazh-bani/" data-service-item="Демонтаж бани">Демонтаж бани</a></li><li><a href="/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/snos-saraev/" data-service-item="Снос сараев">Снос сараев</a></li><li><a href="/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/demontazh-verandy/" data-service-item="Демонтаж веранды">Демонтаж веранды</a></li><li><a href="/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/vyvoz-betonnykh-plit-s-uchastka/" data-service-item="Вывоз бетонных плит с участка" title="Вывоз бетонных плит с участка" aria-label="Вывоз бетонных плит с участка">Вывоз бетонных плит</a></li><li><a href="/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/demontazh-styazhki/" data-service-item="Демонтаж стяжки">Демонтаж стяжки</a></li><li><a href="/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/demontazh-trotuarnoy-plitki/" data-service-item="Демонтаж тротуарной плитки" title="Демонтаж тротуарной плитки" aria-label="Демонтаж тротуарной плитки">Демонтаж плитки</a></li><li><a href="/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/demontazh-otmostki/" data-service-item="Демонтаж отмостки">Демонтаж отмостки</a></li><li><a href="/uslugi/snos-i-demontazh/drugie-demontazhnye-raboty/razbor-pechi-v-dome/" data-service-item="Разбор печи в доме">Разбор печи в доме</a></li></ul></section></div></details><details class="sg-mobile-service-group" id="sg-mobile-service-8"><summary>Инженерный замер</summary><a class="sg-mobile-category-link" href="/uslugi/inzhenernyy-zamer/">Открыть направление <svg class="sg-mobile-link-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/></svg></a><div class="sg-mobile-service-panel"><section class="sg-mobile-subcategory"><h3><a href="/uslugi/inzhenernyy-zamer/geodeziya-i-izmereniya/">Геодезия и измерения</a></h3><ul><li><a href="/uslugi/inzhenernyy-zamer/geodeziya-i-izmereniya/inzhenernyy-zamer/" data-service-item="Инженерный замер">Инженерный замер</a></li></ul></section></div></details></div></details></div>
</aside>


  
  <div class="sg-contact-backdrop" id="sg-contact-backdrop" aria-hidden="true"></div>
  <aside class="sg-contact-drawer" id="sg-contact-drawer" role="dialog" aria-modal="true"
         aria-labelledby="sg-contact-drawer-title" aria-hidden="true" tabindex="-1">
    <div class="sg-drawer-hero">
      <div class="sg-drawer-brandline"><span class="sg-drawer-branddot"></span> СТРОЙ ГАРАНТ · СВЯЗЬ</div>
      <button class="sg-drawer-close" type="button" aria-label="Закрыть контакты" data-sg-drawer-close>
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 6 12 12M18 6 6 18"/></svg>
      </button>
      <span class="sg-drawer-eyebrow">МЫ НА СВЯЗИ</span>
      <h2 id="sg-contact-drawer-title">Свяжитесь с нами</h2>
      <p>Позвоните или напишите — обсудим ваш участок и подскажем, с чего начать</p>
    </div>
    <div class="sg-drawer-content">
      <section class="sg-drawer-section" aria-label="Телефоны">
        <span class="sg-drawer-kicker">ПОЗВОНИТЬ</span>
        <a class="sg-drawer-phone" href="tel:+79037252015">
          <span class="sg-drawer-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3h4l2 5-3 2a15 15 0 0 0 6 6l2-3 5 2v4c0 1-1 2-2 2C10 20 4 14 3 5c0-1 1-2 2-2Z"/></svg></span>
          <span><small>Основной телефон</small><strong>+7 (903) 725-20-15</strong></span>
          <svg class="sg-drawer-arrow" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14m-6-6 6 6-6 6"/></svg>
        </a>
        <a class="sg-drawer-phone" href="tel:+74957252015">
          <span class="sg-drawer-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 3h4l2 5-3 2a15 15 0 0 0 6 6l2-3 5 2v4c0 1-1 2-2 2C10 20 4 14 3 5c0-1 1-2 2-2Z"/></svg></span>
          <span><small>Дополнительный телефон</small><strong>+7 (495) 725-20-15</strong></span>
          <svg class="sg-drawer-arrow" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14m-6-6 6 6-6 6"/></svg>
        </a>
      </section>
      <section class="sg-drawer-section" aria-label="Электронная почта">
        <span class="sg-drawer-kicker">НАПИСАТЬ НА ПОЧТУ</span>
        <a class="sg-drawer-email" href="mailto:ava-stroy-garant@yandex.ru">
          <span class="sg-drawer-icon"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="m4 7 8 6 8-6"/></svg></span>
          <span><small>Электронная почта</small><strong>ava-stroy-garant@yandex.ru</strong></span>
        </a>
      </section>
      <section class="sg-drawer-section" aria-label="Мессенджеры и социальные сети">
        <span class="sg-drawer-kicker">МЕССЕНДЖЕРЫ И СОЦСЕТИ</span>
        <div class="sg-drawer-socials">
          <a class="sg-drawer-social" href="https://wa.me/79150887040" target="_blank" rel="noopener noreferrer" aria-label="WhatsApp">
            <svg class="sg-wa" viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M20.2 11.7a8.2 8.2 0 0 1-12.1 7.2L3 20l1.2-4.9a8.2 8.2 0 1 1 16-3.4Z" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/><path d="M8.2 7.8c.3-.5.6-.5 1-.5.2 0 .4 0 .6.5l.8 1.8c.1.3.1.5-.1.7l-.6.7c-.2.2-.2.4 0 .7.6 1 1.5 1.8 2.5 2.3.3.2.5.1.7-.1l.8-.9c.2-.2.4-.2.7-.1l1.8.9c.3.1.4.3.4.6-.1.8-.5 1.4-1.2 1.7-.7.3-1.5.3-2.4 0-1.1-.4-2.5-1.3-3.7-2.6-1.2-1.3-1.9-2.7-2.1-3.8-.2-.8.1-1.5.8-1.9Z" fill="currentColor"/></svg>
            <span>WhatsApp</span>
          </a>
          <a class="sg-drawer-social" href="https://max.ru/u/f9LHodD0cOK4omZ6rqSaYRT_SvM6MMbjWTgczc88l3mH_JtbC2G6n6eNlQs" target="_blank" rel="noopener noreferrer" aria-label="MAX">
            <svg class="sg-max" viewBox="0 0 1000 1000" aria-hidden="true"><defs><linearGradient id="sg-max-gradient" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#35b8ff"/><stop offset="1" stop-color="#8152e9"/></linearGradient></defs><rect width="1000" height="1000" rx="250" fill="url(#sg-max-gradient)"/><path fill="#fff" fill-rule="evenodd" d="M508 878c-75 0-110-11-170-55-38 49-160 88-165 22 0-49-11-91-24-137-14-56-31-119-31-209 0-217 178-380 388-380 211 0 376 171 376 382 1 207-166 376-374 377m3-572c-103-5-183 66-200 177-15 92 11 204 33 210 11 3 37-19 54-36a190 190 0 0 0 93 33c106 5 197-76 204-182 4-106-78-196-184-202Z"/></svg>
            <span>MAX</span>
          </a>
          <a class="sg-drawer-social" href="https://m.vk.ru/avastroygarant" target="_blank" rel="noopener noreferrer" aria-label="VK">
            <svg class="sg-vk" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M3.2 7.2h3.1c.2 3.3 1.5 4.7 2.5 5V7.2h2.9v2.9c1-.1 2.1-1.4 2.5-2.9h2.9c-.2 2.1-1.6 3.7-2.7 4.4 1.1.6 2.7 2 3.3 4.9h-3.1c-.5-1.7-1.7-3-2.9-3.1v3.1h-.4c-4.7 0-7.9-3.2-8.1-9.3Z"/></svg>
            <span>VK</span>
          </a>
          <a class="sg-drawer-social" href="https://t.me/u_darbina" target="_blank" rel="noopener noreferrer" aria-label="Telegram">
            <svg class="sg-tg" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="m21.4 4.2-3.2 15.1c-.2 1.1-.9 1.3-1.8.8l-5-3.7-2.4 2.3c-.3.3-.6.6-1.2.6l.4-5.1 9.3-8.4c.4-.4-.1-.6-.6-.2L5.4 12.8.5 11.3c-1.1-.3-1.1-1.1.2-1.6L19.8 2.3c.9-.3 1.8.2 1.6 1.9Z"/></svg>
            <span>Telegram</span>
          </a>
        </div>
      </section>
      <section class="sg-drawer-address" aria-label="Юридический адрес компании">
        <span class="sg-drawer-address-title">ЮРИДИЧЕСКИЙ АДРЕС</span>
        <address>г. Москва, пос. Сосенское, б-р Скандинавский, д. 4, к. 1, кв. 150</address>
        <div class="sg-drawer-map">
          <iframe title="Яндекс Карта — юридический адрес Строй Гарант" data-sg-map-frame data-map-src="https://yandex.ru/map-widget/v1/?text=%D0%B3.%20%D0%9C%D0%BE%D1%81%D0%BA%D0%B2%D0%B0%2C%20%D0%BF%D0%BE%D1%81.%20%D0%A1%D0%BE%D1%81%D0%B5%D0%BD%D1%81%D0%BA%D0%BE%D0%B5%2C%20%D0%B1-%D1%80%20%D0%A1%D0%BA%D0%B0%D0%BD%D0%B4%D0%B8%D0%BD%D0%B0%D0%B2%D1%81%D0%BA%D0%B8%D0%B9%2C%20%D0%B4.%204%2C%20%D0%BA.%201%2C%20%D0%BA%D0%B2.%20150&z=16&lang=ru_RU" loading="eager" referrerpolicy="no-referrer-when-downgrade" allowfullscreen></iframe>
        </div>
        <a class="sg-drawer-map-link" href="https://yandex.ru/maps/?text=%D0%B3.%20%D0%9C%D0%BE%D1%81%D0%BA%D0%B2%D0%B0%2C%20%D0%BF%D0%BE%D1%81.%20%D0%A1%D0%BE%D1%81%D0%B5%D0%BD%D1%81%D0%BA%D0%BE%D0%B5%2C%20%D0%B1-%D1%80%20%D0%A1%D0%BA%D0%B0%D0%BD%D0%B4%D0%B8%D0%BD%D0%B0%D0%B2%D1%81%D0%BA%D0%B8%D0%B9%2C%20%D0%B4.%204%2C%20%D0%BA.%201%2C%20%D0%BA%D0%B2.%20150&z=16" target="_blank" rel="noopener noreferrer">Открыть адрес в Яндекс Картах <svg class="sg-drawer-map-link__icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M13 5h6v6"/><path d="m19 5-9 9"/><path d="M17 13v6H5V7h6"/></svg></a>
      </section>
      <div class="sg-requisites">
        <strong>РЕКВИЗИТЫ</strong>
        <p>ИП Агамалян Хачик Андраникович<br>
          ИНН 775154916075 · ОГРНИП 324774600025504</p>
      </div>
      <button class="sg-drawer-callback" type="button" data-modal-open="callback">Вызвать мастера</button>
      <p class="sg-drawer-footnote">Выберите удобный способ связи — ответим на вопросы о вашем участке</p>
    </div>
  </aside>

    <dialog class="sg-contact-modal" id="sg-contact-modal" aria-labelledby="sg-modal-title">
    <div class="sg-modal-card">
      <button class="sg-modal-close" type="button" aria-label="Закрыть окно" data-sg-modal-close>
        <svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>
      </button>
      <div class="sg-modal-visual">
        <img src="/assets/callback-city-landscape.webp" alt="Современная благоустроенная городская территория" width="1024" height="1536" loading="lazy" decoding="async">
        <div class="sg-modal-visual-copy">
          <span>СТРОЙ ГАРАНТ · БЛАГОУСТРОЙСТВО</span>
          <strong>Создаём комфортное пространство — от идеи до результата</strong>
        </div>
      </div>
      <div class="sg-modal-content">
        <span class="sg-modal-kicker">СТРОЙ ГАРАНТ · ЗАЯВКА</span>
        <h2 id="sg-modal-title">Вызвать мастера</h2>
        <p class="sg-modal-description">Оставьте имя и телефон — мы свяжемся с вами, чтобы обсудить задачу и удобное время.</p>
        <form class="sg-callback-form" id="sg-callback-form" action="/form-handler.php" method="post" data-sg-mail-form>
          <input type="hidden" name="form_name" value="Вызвать мастера">
          <input type="hidden" name="page_url" value="">
          <div class="sg-form-honeypot" aria-hidden="true"><label>Оставьте поле пустым<input type="text" name="website" value="" tabindex="-1" autocomplete="off"></label></div>
          <label>Ваше имя
            <input type="text" name="name" autocomplete="name" maxlength="100" placeholder="Как к вам обращаться" required>
          </label>
          <label>Телефон
            <input type="tel" name="phone" inputmode="numeric" autocomplete="tel" placeholder="+7 (___) ___-__-__" maxlength="18" pattern="\+7 \(\d{3}\) \d{3}-\d{2}-\d{2}" title="Введите номер в формате +7 (999) 999-99-99" required>
          </label>
          <label class="sg-consent">
            <input type="checkbox" name="personal_data_consent" value="yes" required>
            <span>Согласен на обработку персональных данных в соответствии с <a href="/privacy-policy/" target="_blank" rel="noopener noreferrer">политикой конфиденциальности</a> и <a href="/personal-data-consent/" target="_blank" rel="noopener noreferrer">согласием на обработку данных</a>.</span>
          </label>
          <button class="sg-modal-submit" type="submit"><span data-sg-submit-label>Отправить заявку</span></button>
          <p class="sg-form-status" id="sg-form-status" data-state="" role="status" aria-live="polite" hidden><span data-sg-status-message></span></p>
        </form>
      </div>
    </div>
  </dialog>

  