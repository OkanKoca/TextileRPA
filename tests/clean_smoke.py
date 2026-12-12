from io import BytesIO
from openpyxl import load_workbook
from playwright.sync_api import sync_playwright

url = "http://127.0.0.1"
expected = {2: "cancelled", 3: "waiting", 5: "review", 6: "review", 7: "waiting",
            9: "review", 12: "review", 13: "review"}
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()
    for health in ("http://simulation:8000/health", url + "/api/health"):
        response = page.request.get(health)
        print(health, response.status, response.text())
        assert response.status == 200 and response.json()["status"] == "ok"
    assert page.request.get(url + "/api/state").json()["runs"] == []
    assert page.goto(url).status == 200
    page.get_by_text("Canlı bağlantı", exact=True).wait_for()
    print(browser.version, page.title())
    page.get_by_role("button", name="Çalışma başlat").click()
    page.get_by_role("button", name="Tüm siparişler").click()
    with page.expect_response(url + "/api/runs") as event:
        page.get_by_role("button", name="Başlat", exact=True).click()
    assert event.value.status == 202
    endpoint = url + "/api/runs/" + str(event.value.json()["id"])
    page.get_by_text("Tamamlandı", exact=True).wait_for(timeout=120000)
    page.get_by_text("20 / 20 sipariş işlendi", exact=True).wait_for()
    run = page.request.get(endpoint).json()
    keys = ("processed", "shipped", "review", "waiting", "cancelled", "errors")
    print(run["status"], {k:run[k] for k in keys})
    assert run["status"] == "completed"
    assert [run[k] for k in keys] == [20, 12, 5, 2, 1, 0]
    assert {row["order_no"]:row["status"] for row in run["items"]} == {
        f"SIP-{1000+i}": expected.get(i,"shipped") for i in range(1,21)}
    assert len(page.request.get(url + "/api/state").json()["reviews"]) == 4
    report = page.request.get(endpoint + "/report.xlsx")
    assert report.status == 200
    book = load_workbook(BytesIO(report.body()), read_only=True)
    print("Excel",book.sheetnames)
    book.close()
    browser.close()
