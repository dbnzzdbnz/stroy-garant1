from __future__ import annotations
import base64, hashlib, json, os, re, shutil, subprocess, sys, tempfile, traceback
from pathlib import Path
from urllib.parse import urlparse
sys.path.insert(0, os.environ["CLOUD_SANDBOX_HELPERS"])
from site_handler import SiteFilesApiClient

api = SiteFilesApiClient.from_environment()
EXPECTED_HOME_SHA = "600cf61d535f9e554322dabe5da434c3f99fc2d469bcd579886114bd475ccbea"
EXPECTED_ROUTER_SHA = "4e4f1e11ade53946ba357e7353a09b9a506e2fd0206bec1d46dd632a1a87ddd5"
banned_review_terms = [
    "\u0418\u0418\u2011\u0438\u043b\u043b\u044e\u0441\u0442\u0440\u0430\u0446\u0438\u044f", "\u043d\u0435 \u0444\u043e\u0442\u043e \u0437\u0430\u043a\u0430\u0437\u0447\u0438\u043a\u0430", "\u041c\u0430\u043a\u0435\u0442 \u0442\u0435\u043a\u0441\u0442\u0430",
    "\u0414\u0435\u043c\u043e\u043d\u0441\u0442\u0440\u0430\u0446\u0438\u043e\u043d\u043d\u044b\u0439 \u043f\u0440\u0438\u043c\u0435\u0440", "\u041f\u0440\u0438\u043c\u0435\u0440 \u0444\u043e\u0440\u043c\u0443\u043b\u0438\u0440\u043e\u0432\u043a\u0438",
    "\u0434\u0435\u043c\u043e\u043d\u0441\u0442\u0440\u0430\u0446\u0438\u043e\u043d\u043d\u044b\u0435 \u043e\u0442\u0437\u044b\u0432\u044b", "\u043f\u0440\u0438\u043c\u0435\u0440\u044b \u043e\u0442\u0437\u044b\u0432\u043e\u0432 \u043f\u043e \u043d\u0430\u043f\u0440\u0430\u0432\u043b\u0435\u043d\u0438\u044f\u043c \u0440\u0430\u0431\u043e\u0442",
    "\u0414\u0415\u041c\u041e\u041d\u0421\u0422\u0420\u0410\u0426\u0418\u041e\u041d\u041d\u042b\u0419 \u0420\u0410\u0417\u0414\u0415\u041b", "\u0443\u0441\u043b\u043e\u0432\u043d\u0430\u044f \u043e\u0446\u0435\u043d\u043a\u0430",
    "sg-demo-reviews", "sg-demo-review", "\u0414\u0435\u043c\u043e\u043d\u0441\u0442\u0440\u0430\u0446\u0438\u043e\u043d\u043d\u0430\u044f \u0438\u043b\u043b\u044e\u0441\u0442\u0440\u0430\u0446\u0438\u044f"
]
report = {
    "status": "running",
    "site": "https://stroy-garant1.ru/",
    "changes": [],
    "backups": [],
    "pre_write": {},
    "post_write": {},
    "browser_qa": {},
    "database_accessed": False,
    "database_modified": False,
    "rollback_performed": False,
    "credentials_emitted": False
}
artifacts = Path(os.environ["CLOUD_TASK_ARTIFACTS"])
artifacts.mkdir(parents=True, exist_ok=True)

def read_file(path: str, chunk_bytes: int = 262144) -> bytes:
    data = bytearray()
    offset = 0
    while True:
        response = api.read_chunk(path, offset=offset, limit=chunk_bytes)
        encoded = response.get("content_base64")
        if not isinstance(encoded, str):
            raise RuntimeError(f"Site Files API returned no content for {path}")
        block = base64.b64decode(encoded, validate=True)
        data.extend(block)
        offset += len(block)
        if response.get("eof") is True:
            return bytes(data)
        if not block:
            raise RuntimeError(f"Empty non-EOF read for {path}")

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def unique_backup_path(stem: str) -> str:
    candidate = f"private-backups/{stem}.bak"
    index = 2
    while api.exists(candidate):
        candidate = f"private-backups/{stem}-{index}.bak"
        index += 1
        if index > 20:
            raise RuntimeError(f"Could not select a free private backup path for {stem}")
    return candidate

def copy_and_verify_backup(source: str, destination: str, expected_hash: str) -> dict:
    api.copy(source, destination, create_parents=True)
    backup_hash = api.hash(destination)
    if backup_hash.get("sha256") != expected_hash:
        raise RuntimeError(f"Backup hash mismatch for {source}")
    return {"source": source, "backup": destination, "sha256": expected_hash,
            "size": backup_hash.get("size"), "verified": True}

def upload_bytes(path: str, content: bytes, *, overwrite: bool, expected_hash: str | None) -> dict:
    temp = tempfile.NamedTemporaryFile(prefix="site-upload-", suffix=Path(path).suffix, delete=False)
    temp_path = Path(temp.name)
    try:
        temp.write(content)
        temp.close()
        return api.upload_file(
            path, temp_path, overwrite=overwrite,
            expected_target_sha256=expected_hash,
            create_parents=True, chunk_bytes=262144
        )
    finally:
        try:
            temp_path.unlink(missing_ok=True)
        except Exception:
            pass

router_written = False
home_written = False
old_home = b""
old_router = b""
new_home_bytes = b""
new_router_bytes = b""
old_home_sha = ""
old_router_sha = ""
new_home_sha = ""
new_router_sha = ""
home_backup = ""
router_backup = ""

try:
    # Confirm the Site Files API and all required features, without touching the database.
    caps = api.capabilities(refresh=True)
    features = caps.get("features", {}) if isinstance(caps, dict) else {}
    if not isinstance(features, dict) or features.get("resumable_upload") is not True:
        raise RuntimeError("The required resumable upload capability is unavailable.")

    # Read only the two active source files. Use bounded chunks for safe Site Files API reads.
    old_home = read_file("index.html")
    old_router = read_file("site-page-router.php")
    old_home_sha = sha(old_home)
    old_router_sha = sha(old_router)
    if old_home_sha != EXPECTED_HOME_SHA:
        raise RuntimeError(f"index.html changed after audit; expected {EXPECTED_HOME_SHA}, got {old_home_sha}. No writes made.")
    if old_router_sha != EXPECTED_ROUTER_SHA:
        raise RuntimeError(f"site-page-router.php changed after audit; expected {EXPECTED_ROUTER_SHA}, got {old_router_sha}. No writes made.")
    report["pre_write"] = {
        "index.html": {"size": len(old_home), "sha256": old_home_sha},
        "site-page-router.php": {"size": len(old_router), "sha256": old_router_sha}
    }

    home = old_home.decode("utf-8-sig")
    router = old_router.decode("utf-8")

    # Remove the complete homepage mock-review section, keeping the #reviews navigation target.
    review_open = '<section class="section section--soft review-section" id="reviews"'
    review_start = home.find(review_open)
    if review_start < 0 or home.find(review_open, review_start + 1) >= 0:
        raise RuntimeError("Expected exactly one homepage #reviews section.")
    review_close_pos = home.find("</section>", review_start)
    if review_close_pos < 0:
        raise RuntimeError("Homepage #reviews section has no closing </section>.")
    review_end = review_close_pos + len("</section>")
    old_review_section = home[review_start:review_end]
    old_review_card_count = len(re.findall(r'<article\b[^>]*class=["\'][^"\']*\breview-card\b', old_review_section, re.I))
    if old_review_card_count != 10:
        raise RuntimeError(f"Expected 10 homepage mock review cards, found {old_review_card_count}.")
    if not all(term.casefold() in old_review_section.casefold() for term in ["\u0418\u0418\u2011\u0438\u043b\u043b\u044e\u0441\u0442\u0440\u0430\u0446\u0438\u044f", "\u041c\u0430\u043a\u0435\u0442 \u0442\u0435\u043a\u0441\u0442\u0430", "\u041f\u0440\u0438\u043c\u0435\u0440 \u0444\u043e\u0440\u043c\u0443\u043b\u0438\u0440\u043e\u0432\u043a\u0438"]):
        raise RuntimeError("Homepage review section did not match the reviewed mock-content block.")

    clean_home_review_section = """<section class="section section--soft review-section" id="reviews" aria-labelledby="reviews-title">
  <div class="wrap">
    <div class="showcase-heading">
      <div class="showcase-heading__copy">
        <div class="section-kicker">\u041e\u0431\u0440\u0430\u0442\u043d\u0430\u044f \u0441\u0432\u044f\u0437\u044c</div>
        <h2 id="reviews-title">\u041e\u0442\u0437\u044b\u0432\u044b <span>\u043a\u043b\u0438\u0435\u043d\u0442\u043e\u0432</span></h2>
        <p>\u0415\u0441\u043b\u0438 \u0432\u044b \u0443\u0436\u0435 \u0441\u043e\u0442\u0440\u0443\u0434\u043d\u0438\u0447\u0430\u043b\u0438 \u0441 \u043d\u0430\u043c\u0438, \u0440\u0430\u0441\u0441\u043a\u0430\u0436\u0438\u0442\u0435 \u043e \u0441\u0432\u043e\u0451\u043c \u043e\u043f\u044b\u0442\u0435 \u0438 \u043f\u043e\u0434\u0435\u043b\u0438\u0442\u0435\u0441\u044c \u0432\u043f\u0435\u0447\u0430\u0442\u043b\u0435\u043d\u0438\u044f\u043c\u0438 \u043e \u0432\u044b\u043f\u043e\u043b\u043d\u0435\u043d\u043d\u044b\u0445 \u0440\u0430\u0431\u043e\u0442\u0430\u0445.</p>
      </div>
      <a class="btn btn--shine" href="/otzyvy/"><span>\u041f\u043e\u0434\u0440\u043e\u0431\u043d\u0435\u0435</span><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 12h15M13 5l7 7-7 7"/></svg></a>
    </div>
  </div>
</section>"""
    home = home[:review_start] + clean_home_review_section + home[review_end:]

    # The other two matching buttons are in the portfolio and company sections.
    # Their target pages exist and return HTTP 200: /raboty/ and /o-kompanii/.
    button_pattern = re.compile(r'(<a class="btn btn--shine" href="#contacts">)(<span>\u041f\u043e\u0434\u0440\u043e\u0431\u043d\u0435\u0435</span>)', re.I)
    button_matches = list(button_pattern.finditer(home))
    if len(button_matches) != 2:
        raise RuntimeError(f"Expected exactly 2 remaining '\u041f\u043e\u0434\u0440\u043e\u0431\u043d\u0435\u0435' buttons with href=#contacts after review-section replacement; found {len(button_matches)}.")
    destinations = ["/raboty/", "/o-kompanii/"]
    button_index = 0
    def fix_button(match):
        global_dummy = None
        nonlocal_index = 0
        # The replacement closure uses the current button index in the outer task scope.
        nonlocal_vars["value"] += 1
        href = destinations[nonlocal_vars["value"] - 1]
        return f'<a class="btn btn--shine" href="{href}">' + match.group(2)
    nonlocal_vars = {"value": 0}
    home = button_pattern.sub(fix_button, home)
    if nonlocal_vars["value"] != 2:
        raise RuntimeError("Homepage CTA replacement count mismatch.")
    new_home_bytes = home.encode("utf-8")
    new_home_sha = sha(new_home_bytes)

    # Remove the entire PHP-generated mock-review data block, from its private data
    # arrays through the review-card HTML builder, before $portfolioFiles begins.
    object_matches = list(re.finditer(r'\$objectVisuals\s*=\s*\[', router))
    portfolio_match = re.search(r'\$portfolioFiles\s*=\s*\[', router)
    if len(object_matches) != 1 or not portfolio_match:
        raise RuntimeError(f"Expected one objectVisuals data block and a portfolioFiles block; got {len(object_matches)} and {bool(portfolio_match)}.")
    object_start = object_matches[0].start()
    portfolio_start = router.find("$portfolioFiles = [", object_start)
    if portfolio_start < 0:
        raise RuntimeError("Could not locate portfolioFiles following the review data block.")
    old_review_generator = router[object_start:portfolio_start]
    required_generator_markers = ["$demoReviewTexts", "$visualGallery", "sg-demo-reviews", "\u0414\u0435\u043c\u043e\u043d\u0441\u0442\u0440\u0430\u0446\u0438\u043e\u043d\u043d\u044b\u0435 \u043e\u0442\u0437\u044b\u0432\u044b"]
    if not all(marker.casefold() in old_review_generator.casefold() for marker in required_generator_markers):
        raise RuntimeError("The selected PHP source range does not contain the complete reviewed mock-review generator.")
    router = router[:object_start] + router[portfolio_start:]

    # Replace the /otzyvy/ route metadata and page body with a truthful contact invitation.
    branch_start = router.find("if ($slug === 'otzyvy') {")
    branch_end = router.find("} elseif ($slug === 'raboty')", branch_start + 1)
    if branch_start < 0 or branch_end < 0:
        raise RuntimeError("Could not locate the /otzyvy/ route branch.")
    old_route_branch = router[branch_start:branch_end + 1]
    if not all(term.casefold() in old_route_branch.casefold() for term in ["\u0414\u0435\u043c\u043e\u043d\u0441\u0442\u0440\u0430\u0446\u0438\u043e\u043d\u043d\u044b\u0435 \u043e\u0442\u0437\u044b\u0432\u044b", "\u041f\u0440\u0438\u043c\u0435\u0440\u044b \u043e\u0442\u0437\u044b\u0432\u043e\u0432 \u043f\u043e \u043d\u0430\u043f\u0440\u0430\u0432\u043b\u0435\u043d\u0438\u044f\u043c \u0440\u0430\u0431\u043e\u0442", "$visualGallery"]):
        raise RuntimeError("The /otzyvy/ route branch did not match the reviewed demo route.")
    clean_route_branch = """if ($slug === 'otzyvy') {
        $pageTitle = '\u041e\u0442\u0437\u044b\u0432\u044b \u043a\u043b\u0438\u0435\u043d\u0442\u043e\u0432 \u2014 \u0421\u0442\u0440\u043e\u0439 \u0413\u0430\u0440\u0430\u043d\u0442';
        $pageDescription = '\u041a\u0430\u043a \u043f\u043e\u0434\u0435\u043b\u0438\u0442\u044c\u0441\u044f \u0432\u043f\u0435\u0447\u0430\u0442\u043b\u0435\u043d\u0438\u044f\u043c\u0438 \u043e \u0432\u044b\u043f\u043e\u043b\u043d\u0435\u043d\u043d\u044b\u0445 \u0440\u0430\u0431\u043e\u0442\u0430\u0445 \u0421\u0442\u0440\u043e\u0439 \u0413\u0430\u0440\u0430\u043d\u0442. \u041a\u043e\u043d\u0442\u0430\u043a\u0442\u044b \u0434\u043b\u044f \u043e\u0431\u0440\u0430\u0442\u043d\u043e\u0439 \u0441\u0432\u044f\u0437\u0438.';
        $pageHeroTitle = '\u041e\u0442\u0437\u044b\u0432\u044b \u043a\u043b\u0438\u0435\u043d\u0442\u043e\u0432';
        $pageHeroEyebrow = '\u0421\u0422\u0420\u041e\u0419 \u0413\u0410\u0420\u0410\u041d\u0422 \u00b7 \u041e\u0411\u0420\u0410\u0422\u041d\u0410\u042f \u0421\u0412\u042f\u0417\u042c';
        $pageHeroIntro = '\u0415\u0441\u043b\u0438 \u0432\u044b \u0443\u0436\u0435 \u0441\u043e\u0442\u0440\u0443\u0434\u043d\u0438\u0447\u0430\u043b\u0438 \u0441 \u043d\u0430\u043c\u0438, \u0440\u0430\u0441\u0441\u043a\u0430\u0436\u0438\u0442\u0435 \u043e \u0441\u0432\u043e\u0451\u043c \u043e\u043f\u044b\u0442\u0435. \u0414\u043b\u044f \u043e\u0431\u0440\u0430\u0442\u043d\u043e\u0439 \u0441\u0432\u044f\u0437\u0438 \u0432\u043e\u0441\u043f\u043e\u043b\u044c\u0437\u0443\u0439\u0442\u0435\u0441\u044c \u043a\u043e\u043d\u0442\u0430\u043a\u0442\u0430\u043c\u0438 \u043a\u043e\u043c\u043f\u0430\u043d\u0438\u0438.';
        $pageHeroImage = '';
        $pageRobots = 'noindex,follow';
        $pageStylesheetUrl = '/css/internal-pages.css?v=20261207-reviews-clean1';
        $main = '<section class="sg-contact-preparation" aria-labelledby="sg-review-invite-title"><div class="sg-section-heading"><h2 id="sg-review-invite-title">\u041f\u043e\u0434\u0435\u043b\u0438\u0442\u0435\u0441\u044c \u0432\u043f\u0435\u0447\u0430\u0442\u043b\u0435\u043d\u0438\u044f\u043c\u0438 \u043e \u0441\u043e\u0442\u0440\u0443\u0434\u043d\u0438\u0447\u0435\u0441\u0442\u0432\u0435</h2><p>\u0427\u0442\u043e\u0431\u044b \u043e\u0441\u0442\u0430\u0432\u0438\u0442\u044c \u043e\u0442\u0437\u044b\u0432 \u043e \u0432\u044b\u043f\u043e\u043b\u043d\u0435\u043d\u043d\u044b\u0445 \u0440\u0430\u0431\u043e\u0442\u0430\u0445, \u0441\u0432\u044f\u0436\u0438\u0442\u0435\u0441\u044c \u0441 \u043d\u0430\u043c\u0438 \u0447\u0435\u0440\u0435\u0437 \u0441\u0442\u0440\u0430\u043d\u0438\u0446\u0443 \u043a\u043e\u043d\u0442\u0430\u043a\u0442\u043e\u0432.</p></div></section>';
    }"""
    router = router[:branch_start] + clean_route_branch + router[branch_end + 1:]
    new_router_bytes = router.encode("utf-8")
    new_router_sha = sha(new_router_bytes)

    # Source-level assertions before any write.
    for term in ["$objectVisuals", "$demoReviewTexts", "sg-demo-reviews", "\u041f\u0440\u0438\u043c\u0435\u0440\u044b \u043e\u0442\u0437\u044b\u0432\u043e\u0432 \u043f\u043e \u043d\u0430\u043f\u0440\u0430\u0432\u043b\u0435\u043d\u0438\u044f\u043c \u0440\u0430\u0431\u043e\u0442", "\u0414\u0435\u043c\u043e\u043d\u0441\u0442\u0440\u0430\u0446\u0438\u043e\u043d\u043d\u044b\u0435 \u043e\u0442\u0437\u044b\u0432\u044b", "\u0414\u0435\u043c\u043e\u043d\u0441\u0442\u0440\u0430\u0446\u0438\u043e\u043d\u043d\u044b\u0439 \u0440\u0430\u0437\u0434\u0435\u043b"]:
        if term.casefold() in router.casefold():
            raise RuntimeError(f"Review mock-content source string remains in site-page-router.php: {term}")
    for term in ["\u0418\u0418\u2011\u0438\u043b\u043b\u044e\u0441\u0442\u0440\u0430\u0446\u0438\u044f", "\u043d\u0435 \u0444\u043e\u0442\u043e \u0437\u0430\u043a\u0430\u0437\u0447\u0438\u043a\u0430", "\u041c\u0430\u043a\u0435\u0442 \u0442\u0435\u043a\u0441\u0442\u0430", "\u0414\u0435\u043c\u043e\u043d\u0441\u0442\u0440\u0430\u0446\u0438\u043e\u043d\u043d\u044b\u0439 \u043f\u0440\u0438\u043c\u0435\u0440", "\u041f\u0440\u0438\u043c\u0435\u0440 \u0444\u043e\u0440\u043c\u0443\u043b\u0438\u0440\u043e\u0432\u043a\u0438", "\u0434\u0435\u043c\u043e\u043d\u0441\u0442\u0440\u0430\u0446\u0438\u043e\u043d\u043d\u044b\u0435 \u043c\u0430\u043a\u0435\u0442\u044b"]:
        if term.casefold() in home.casefold():
            raise RuntimeError(f"Review mock-content string remains in index.html: {term}")
    if home.count('href="/raboty/"') < 1 or home.count('href="/otzyvy/"') != 1 or home.count('href="/o-kompanii/"') < 1:
        raise RuntimeError("One or more corrected homepage destination URLs are missing.")
    if re.search(r'<a class="btn btn--shine" href="#contacts"><span>\u041f\u043e\u0434\u0440\u043e\u0431\u043d\u0435\u0435</span>', home, re.I):
        raise RuntimeError("A matching homepage '\u041f\u043e\u0434\u0440\u043e\u0431\u043d\u0435\u0435' button still points to #contacts.")

    # Lint the updated PHP before changing live files.
    php = shutil.which("php")
    if not php:
        raise RuntimeError("PHP CLI is unavailable; refusing to publish without a PHP syntax check.")
    lint_file = tempfile.NamedTemporaryFile(prefix="site-router-lint-", suffix=".php", delete=False)
    lint_path = Path(lint_file.name)
    try:
        lint_file.write(new_router_bytes)
        lint_file.close()
        lint = subprocess.run([php, "-l", str(lint_path)], capture_output=True, text=True, timeout=90)
        report["pre_write"]["php_lint"] = {"returncode": lint.returncode, "stdout": lint.stdout.strip(), "stderr": lint.stderr.strip()}
        if lint.returncode != 0:
            raise RuntimeError("PHP syntax check failed for the proposed site-page-router.php; no live writes made.")
    finally:
        lint_path.unlink(missing_ok=True)

    # Create independent server-side backups and verify their hashes before writes.
    home_backup = unique_backup_path("production-review-cleanup-index-html-20261207")
    router_backup = unique_backup_path("production-review-cleanup-site-page-router-php-20261207")
    report["backups"].append(copy_and_verify_backup("index.html", home_backup, old_home_sha))
    report["backups"].append(copy_and_verify_backup("site-page-router.php", router_backup, old_router_sha))

    # Re-check both source hashes immediately before the first write.
    if api.hash("index.html").get("sha256") != old_home_sha:
        raise RuntimeError("index.html changed after backups; no writes made.")
    if api.hash("site-page-router.php").get("sha256") != old_router_sha:
        raise RuntimeError("site-page-router.php changed after backups; no writes made.")

    # Publish router first using the Site Files API's compare-and-swap upload.
    upload_bytes("site-page-router.php", new_router_bytes, overwrite=True, expected_hash=old_router_sha)
    router_written = True
    router_after = api.hash("site-page-router.php")
    if router_after.get("sha256") != new_router_sha:
        raise RuntimeError("site-page-router.php post-write SHA-256 mismatch.")

    # Publish homepage only after router write is verified.
    if api.hash("index.html").get("sha256") != old_home_sha:
        raise RuntimeError("index.html changed between verified router and homepage writes.")
    api.write_bytes("index.html", new_home_bytes, create_parents=False)
    home_written = True
    home_after = api.hash("index.html")
    if home_after.get("sha256") != new_home_sha:
        raise RuntimeError("index.html post-write SHA-256 mismatch.")

    # Read back the live source bytes to ensure they match the planned payloads.
    final_home = read_file("index.html")
    final_router = read_file("site-page-router.php")
    if sha(final_home) != new_home_sha or sha(final_router) != new_router_sha:
        raise RuntimeError("Read-back hash verification failed after publish.")

    report["changes"] = [
        {"file":"index.html","operation":"replace homepage review carousel with truthful feedback section; correct three '\u041f\u043e\u0434\u0440\u043e\u0431\u043d\u0435\u0435' destinations","old_sha256":old_home_sha,"new_sha256":new_home_sha,"size_before":len(old_home),"size_after":len(new_home_bytes),"homepage_mock_review_cards_removed":old_review_card_count},
        {"file":"site-page-router.php","operation":"remove all PHP-generated fake review data/cards and replace /otzyvy/ route with a feedback invitation","old_sha256":old_router_sha,"new_sha256":new_router_sha,"size_before":len(old_router),"size_after":len(new_router_bytes)}
    ]
    report["post_write"] = {
        "index.html":{"sha256":sha(final_home),"size":len(final_home),"read_back_verified":True},
        "site-page-router.php":{"sha256":sha(final_router),"size":len(final_router),"read_back_verified":True},
        "php_lint":{"returncode":lint.returncode,"stdout":lint.stdout.strip()}
    }

    # Browser QA on all relevant routes and CTA destinations.
    from playwright.sync_api import sync_playwright
    console_errors = []
    page_errors = []
    browser_results = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width":1440,"height":1000}, device_scale_factor=1)
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda exc: page_errors.append(str(exc)))
        for key,url in [
            ("home","https://stroy-garant1.ru/"),
            ("reviews","https://stroy-garant1.ru/otzyvy/"),
            ("portfolio","https://stroy-garant1.ru/raboty/"),
            ("about","https://stroy-garant1.ru/o-kompanii/")
        ]:
            response = page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(600)
            if response is None or response.status != 200:
                raise RuntimeError(f"Browser QA: {key} returned HTTP {None if response is None else response.status}")
            browser_results[key] = {"url":url,"status":response.status,"title":page.title()}
            if key=="home":
                review_card_count = page.locator("#reviews .review-card").count()
                review_text = page.locator("#reviews").inner_text()
                review_html = page.locator("#reviews").inner_html()
                if review_card_count != 0:
                    raise RuntimeError(f"Homepage review carousel still has {review_card_count} cards.")
                for term in ["\u0418\u0418\u2011\u0438\u043b\u043b\u044e\u0441\u0442\u0440\u0430\u0446\u0438\u044f","\u043d\u0435 \u0444\u043e\u0442\u043e \u0437\u0430\u043a\u0430\u0437\u0447\u0438\u043a\u0430","\u041c\u0430\u043a\u0435\u0442 \u0442\u0435\u043a\u0441\u0442\u0430","\u0414\u0435\u043c\u043e\u043d\u0441\u0442\u0440\u0430\u0446\u0438\u043e\u043d\u043d\u044b\u0439 \u043f\u0440\u0438\u043c\u0435\u0440","\u041f\u0440\u0438\u043c\u0435\u0440 \u0444\u043e\u0440\u043c\u0443\u043b\u0438\u0440\u043e\u0432\u043a\u0438","\u0434\u0435\u043c\u043e\u043d\u0441\u0442\u0440\u0430\u0446\u0438\u043e\u043d\u043d\u044b\u0435 \u043c\u0430\u043a\u0435\u0442\u044b"]:
                    if term.casefold() in (review_text + review_html).casefold():
                        raise RuntimeError(f"Homepage #reviews still contains forbidden text: {term}")
                cta = page.locator('a.btn.btn--shine').evaluate_all("(els) => els.filter(a => a.innerText.trim() === '\u041f\u043e\u0434\u0440\u043e\u0431\u043d\u0435\u0435').map(a => a.getAttribute('href'))")
                if cta != ["/raboty/","/otzyvy/","/o-kompanii/"]:
                    raise RuntimeError(f"Homepage '\u041f\u043e\u0434\u0440\u043e\u0431\u043d\u0435\u0435' destination order incorrect: {cta}")
                browser_results["home"].update({"review_cards":review_card_count,"detail_button_hrefs":cta,"review_section_visible_text":review_text[:700]})
                page.screenshot(path=str(artifacts/"homepage-reviews-clean.png"),full_page=True)
            elif key=="reviews":
                body_text = page.locator("body").inner_text()
                content = page.content()
                forbidden = ["\u0434\u0435\u043c\u043e\u043d\u0441\u0442\u0440\u0430\u0446\u0438\u043e\u043d\u043d\u044b\u0435 \u043e\u0442\u0437\u044b\u0432\u044b","\u043f\u0440\u0438\u043c\u0435\u0440\u044b \u043e\u0442\u0437\u044b\u0432\u043e\u0432","\u0434\u0435\u043c\u043e\u043d\u0441\u0442\u0440\u0430\u0446\u0438\u043e\u043d\u043d\u044b\u0439 \u0440\u0430\u0437\u0434\u0435\u043b","\u0434\u0435\u043c\u043e\u043d\u0441\u0442\u0440\u0430\u0446\u0438\u043e\u043d\u043d\u0430\u044f \u0438\u043b\u043b\u044e\u0441\u0442\u0440\u0430\u0446\u0438\u044f","\u0443\u0441\u043b\u043e\u0432\u043d\u0430\u044f \u043e\u0446\u0435\u043d\u043a\u0430","sg-demo-review","sg-demo-reviews","\u0438\u0438-\u0432\u0438\u0437\u0443\u0430\u043b\u0438\u0437\u0430\u0446\u0438\u044f"]
                matches = [term for term in forbidden if term.casefold() in (body_text + content).casefold()]
                card_count = page.locator(".sg-demo-review, .sg-demo-reviews, .review-card").count()
                if matches or card_count:
                    raise RuntimeError(f"/otzyvy/ retains mock review content: matches={matches}, nodes={card_count}")
                browser_results["reviews"].update({"mock_review_nodes":card_count,"forbidden_terms":matches,"body_preview":body_text[:1000]})
                page.screenshot(path=str(artifacts/"reviews-clean.png"),full_page=True)
            else:
                browser_results[key]["page_visible_text_preview"] = page.locator("body").inner_text()[:350]
        browser.close()
    if page_errors:
        raise RuntimeError("Browser page errors after deployment: " + " | ".join(page_errors[:8]))
    report["browser_qa"] = {"pages":browser_results,"page_errors":page_errors,"console_errors":console_errors[:20],"status":"success"}
    report["status"] = "success"

except Exception as exc:
    report["status"] = "failed"
    report["error"] = type(exc).__name__ + ": " + str(exc)
    report["traceback"] = traceback.format_exc()[-8000:]
    # Restore only files actually written, and only if their current hash matches our payload.
    try:
        if home_written:
            current = api.hash("index.html").get("sha256")
            if current == new_home_sha:
                api.write_bytes("index.html", old_home, create_parents=False)
                report["rollback_performed"] = True
    except Exception as rollback_exc:
        report.setdefault("rollback_errors", []).append("index.html: " + str(rollback_exc)[:300])
    try:
        if router_written:
            current = api.hash("site-page-router.php").get("sha256")
            if current == new_router_sha:
                upload_bytes("site-page-router.php", old_router, overwrite=True, expected_hash=new_router_sha)
                report["rollback_performed"] = True
    except Exception as rollback_exc:
        report.setdefault("rollback_errors", []).append("site-page-router.php: " + str(rollback_exc)[:300])

# Store durable report and a short run summary. Site operations above used the Site Files API only.
(artifacts/"reviews-cleanup-deployment-report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print("REVIEWS_CLEANUP_DEPLOYMENT=" + report["status"].upper())
print(json.dumps(report,ensure_ascii=False,indent=2))
if report["status"] != "success":
    raise RuntimeError(report.get("error","Unknown reviews cleanup deployment failure"))
