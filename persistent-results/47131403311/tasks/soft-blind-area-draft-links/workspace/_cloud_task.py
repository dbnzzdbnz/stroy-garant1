from pathlib import Path
import os,json
workspace=Path(os.environ["CLOUD_TASK_WORKSPACE"])
out=Path(os.environ["CLOUD_TASK_ARTIFACTS"]);out.mkdir(parents=True,exist_ok=True)
html=(workspace/"input"/"body.html").read_text(encoding="utf-8")
needle='  <h2>Обсудить устройство мягкой отмостки</h2>'
insert='''  <h2>Другие варианты отмостки</h2>
  <p>Если вы сравниваете разные конструкции, посмотрите также <a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/">все варианты отмостки вокруг дома</a>, <a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/shcheben-i-graviy/">отмостку из щебня и гравия</a>, <a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/betonnaya-otmostka/">бетонную отмостку</a> и <a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/otmostka-iz-trotuarnoy-plitki/">вариант с тротуарной плиткой</a>. Если нужна теплоизоляция, отдельно рассмотрите <a href="/uslugi/blagoustroystvo/otmostka-vokrug-doma/ustroystvo-uteplyonnoy-otmostki/">устройство утеплённой отмостки</a>.</p>

'''+needle
if needle not in html: raise RuntimeError("Expected CTA heading was not found; draft was not modified.")
html=html.replace(needle,insert,1)
(out/"soft-blind-area-body.html").write_text(html,encoding="utf-8")
print(json.dumps({"status":"success","words":len(html.split()),"h1_tags":html.lower().count("<h1"),"h2_tags":html.lower().count("<h2"),"h3_tags":html.lower().count("<h3"),"internal_links":html.count('href="/')},ensure_ascii=False))
