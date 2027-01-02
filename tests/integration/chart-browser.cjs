// Compare the actual chart response against the rendered reader. No computed chart in the browser.
const assert = require('node:assert/strict');

let firstKey;
module.exports = async ({page,phase,origin,snap,button,title,errors}) => {
  const endpoint = origin + '/v1/charts';
  const reader = page.locator('[data-chart]');
  const open = button('Mở lá số');
  const palace = id => reader.locator('[data-palace="'+id+'"]');
  if (phase === 'chart-form' || phase === 'chart-period-form') {
    page.on('request', request => {
      if (/qa-private-marker|2023-01-22/.test(request.url())) errors.push('sensitive URL');
      if (request.method() !== 'GET' && ![endpoint,endpoint+'/preview',endpoint+'/preview/delete'].includes(request.url()))
        errors.push('unexpected write');
    });
    // Model a returning S02 guest. The old path takes precedence over /v1/charts.
    const guestCookies=async()=> (await page.context().cookies(endpoint+'/preview/delete'))
      .filter(c=>c.name==='tuvi_guest').map(c=>c.path);
    await page.context().addCookies([{
      name:'tuvi_guest',value:require('node:crypto').randomBytes(32).toString('hex'),
      domain:new URL(origin).hostname,path:'/v1/charts/preview',secure:true,httpOnly:true,sameSite:'Strict'
    }]);
    assert.deepEqual(await guestCookies(),['/v1/charts/preview']);
    await page.goto(origin);
    await button('Điền ví dụ').press('Enter');
    assert.equal(await page.locator('#local').inputValue(),'01:00');
    if (phase === 'chart-period-form') {
      await page.locator('.birth-more summary').press('Enter');
      await page.locator('#nickname').fill('qa-export-private');
    }
    await button('Kiểm tra ngày giờ sinh').click();
    await title('Xác nhận thông tin');
    await open.waitFor();
    assert.deepEqual(await guestCookies(),['/v1/charts']);
    assert.match(await page.locator('#confirmation').innerText(),/chưa được chuyên gia đối chứng/);
    await snap('chart-confirm');
  } else if (phase === 'chart-down') {
    let release;
    const hold=new Promise(resolve=>{release=resolve;});
    await page.route(endpoint, async route=>{await hold;await route.continue();},{times:1});
    const response=page.waitForResponse(endpoint);
    await open.click();
    try {
      await page.getByRole('status').filter({hasText:'Đang lập lá số'}).waitFor();
      assert(await open.isDisabled());
      await snap('chart-loading');
    } finally { release(); }
    const failure=await response;
    assert.equal(failure.status(),503);
    firstKey=failure.request().headers()['idempotency-key'];
    assert(firstKey);
    await page.locator('[role="alert"]').first().waitFor();
    assert.equal(await reader.count(),0);
    await snap('chart-retry');
  } else if (phase === 'chart-reader' || phase === 'chart-period-reader') {
    const posted = page.waitForResponse(endpoint);
    const read = page.waitForResponse(r=>r.url().startsWith(endpoint+'/') && r.request().method()==='GET');
    await button('Thử lại').press('Enter');
    const success=await posted;
    assert.equal(success.status(),201);
    if(success.request().headers()['idempotency-key']!==firstKey) throw new Error('Retry changed key');
    const response = await read;
    assert.equal(response.status(),200);
    const facts = await response.json();
    assert.equal(response.url(),endpoint+'/'+facts.chart_version_id);
    assert.equal(facts.is_example,false);
    assert.equal(facts.status,'unverified');
    await reader.waitFor();
    // Reading comes first. The grid is one tab away.
    await page.locator('[data-map=ready]').waitFor();
    await button('Lá số').press('Enter');
    await page.locator('[data-chart-status]').filter({hasText:'chưa được chuyên gia đối chứng'}).waitFor();
    const ids = relation => reader.locator('[data-relation="'+relation+'"]')
      .evaluateAll(nodes=>nodes.map(el=>el.dataset.palace).sort());
    // Every star of the response is on screen, rings included. The grid shortens brightness
    // to its initial. Stars of the viewing year belong to the period layer, not to the chart.
    async function compare(grid) {
      assert.equal(await reader.locator('[data-palace]').count(),12);
      for(const p of facts.palaces) {
        const element=palace(p.id);
        const text=await element.textContent();
        assert(text.includes(p.name) && text.includes(p.stem+' '+p.branch));
        const stars=await element.locator('.chart-star:not([data-kind="transit"]) [data-star]')
          .evaluateAll(nodes=>nodes.map(el=>el.dataset.star));
        assert.deepEqual(stars.sort(),p.stars.map(s=>s.name).sort());
        for(const star of p.stars) {
          assert(text.includes(star.name));
          if(star.brightness) assert(text.includes('('+(grid?[...star.brightness][0]:star.brightness)+')'));
        }
        for(const marker of p.markers) assert(text.includes(marker));
        assert.equal(text.includes('Cung Thân'),p.body);
        assert(text.includes(p.life_stage));
      }
      assert.equal(await reader.locator('.chart-star [data-hoa]').count()>=4,true);
    }
    await reader.locator('[data-chart-view="grid"]').waitFor();
    await compare(true);
    assert.equal(facts.palaces.filter(p=>p.body).length,1);
    const shown=await reader.innerText();
    const heaven={...facts.heaven,direction:facts.heaven.direction==='forward'?'Thuận':'Nghịch'};
    for(const value of Object.values(heaven)) assert(shown.includes(String(value)),String(value));
    for(const value of Object.values(facts.birth.pillars)) assert(shown.includes(value),value);
    for(const item of facts.tu_hoa.natal) assert(shown.includes(item.star));
    for(const p of facts.palaces) {
      await palace(p.id).press('Enter');
      await reader.locator('[data-palace="'+p.id+'"][aria-pressed="true"]').waitFor();
      assert.deepEqual(await ids('trine'),[...p.trine].sort());
      assert.deepEqual(await ids('opposite'),[p.opposite]);
      const targets=await reader.locator('[data-chart-lines] line[data-from="'+p.id+'"]')
        .evaluateAll(nodes=>nodes.map(el=>el.dataset.to).sort());
      assert.deepEqual(targets,[...p.trine,p.opposite].sort());
    }
    await page.keyboard.press('Escape');
    assert(await palace(facts.palaces.at(-1).id).evaluate(el=>document.activeElement===el));
    await palace('menh').click();
    await reader.locator('#detail-title:focus').waitFor();
    assert.match(await reader.locator('[data-chart-detail]').innerText(),/Quan Lộc.*Tài Bạch/);
    // From the grid into what the palace means, and back to the same palace at the same place.
    const before=await page.evaluate(()=>scrollY);
    await reader.locator('[data-read-palace]').press('Enter');
    await reader.locator('[data-map-open=menh] #map-open-title:focus').waitFor();
    await reader.locator('[data-map-back]').press('Enter');
    await reader.locator('[data-read-palace]:focus').waitFor();
    await reader.locator('[data-palace=menh][aria-pressed="true"]').waitFor();
    assert(Math.abs(await page.evaluate(()=>scrollY)-before)<3);
    await reader.locator('[data-toggle-lines]').click();
    assert.equal(await reader.locator('[data-chart-lines]').count(),0);
    assert.equal((await ids('trine')).length,2);
    await reader.locator('[data-toggle-lines]').click();
    await reader.locator('[data-chart-zoom]').click();
    await reader.locator('[data-zoomed="true"]').waitFor();
    await reader.locator('[data-chart-zoom]').click();
    await reader.locator('[data-zoomed="false"]').waitFor();
    await snap('chart-grid');
    await page.setViewportSize({width:360,height:844});
    await reader.locator('[data-view="list"]').click();
    await reader.locator('[data-chart-view="list"]').waitFor();
    await compare(false);
    const body=facts.palaces.find(p=>p.body);
    await palace(body.id).click();
    await reader.locator('#detail-title:focus').waitFor();
    const detail=await reader.locator('[data-chart-detail]').innerText();
    assert.match(detail,/Cung Thân/);
    // The four transformations flown from the stem of this palace are listed with their targets.
    for(const flight of body.flights) assert(detail.includes(flight.star),flight.star);
    await snap('chart-list');
    await reader.locator('[data-close-detail]').press('Enter');
    assert(await palace(body.id).evaluate(el=>document.activeElement===el));
    await require('./fit-board.cjs')({page,reader,facts,snap});
    await page.setViewportSize({width:360,height:844});
    await reader.locator('[data-view="list"]').click();
    if (phase === 'chart-period-reader') {
      await reader.locator('[data-layers]').click();
      await require('./period-browser.cjs')({page, snap, button, response, facts});
    }
    assert.equal(page.url(),origin+'/');
    assert(await page.evaluate(()=>!localStorage.length && !sessionStorage.length && !document.cookie.includes('tuvi_guest')));
  } else if (phase === 'chart-discard') {
    const deleted=page.waitForResponse(endpoint+'/preview/delete');
    await button('Sửa thông tin').click();
    assert.equal((await deleted).status(),200);
    await page.locator('#birth button[type=submit]:enabled').waitFor();
    assert.equal(await reader.count(),0);
  } else throw new Error('Unexpected phase');
};
