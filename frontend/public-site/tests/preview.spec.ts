import { test, expect } from '@playwright/test';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { randomBytes } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { fixture, reference, login, inspect, action, submit, record, protectedInput } from './preview-helpers';

test('F31-E2E-001 public ingress, both access links and logout', async ({ page }) => {
  const errors: string[] = []; page.on('pageerror', e => errors.push(e.name));
  expect((await page.goto('/'))?.status()).toBe(200);
  await inspect(page, 'public-home');
  const links = page.locator('a[href="/portal/login/"]');
  expect(await links.count()).toBeGreaterThanOrEqual(2);
  for (let index=0; index<2; index++) {
    await page.goto('/'); await page.locator('a[href="/portal/login/"]').nth(index).click();
    await expect(page).toHaveURL(reference.origin+'/portal/login/');
  }
  await inspect(page, 'login');
  await login(page, 'doctor'); await inspect(page, 'doctor-home');
  await page.getByRole('button', {name:'Cerrar sesión',exact:true}).click();
  await expect(page).toHaveURL(reference.origin+'/'); expect(errors).toEqual([]);
});

test('F31-E2E-002 doctor creates evidence, maintenance progresses, R1 R2 and closure', async ({ browser }) => {
  const contexts = await Promise.all([browser.newContext(),browser.newContext(),browser.newContext()]);
  const [doctor,staff,manager] = await Promise.all(contexts.map(c=>c.newPage()));
  try {
    await login(doctor,'doctor'); await doctor.goto('/portal/tickets/new/');
    await doctor.locator('[name=title]').fill('Preview integral '+Date.now());
    await doctor.locator('[name=description]').fill('Descripción original sintética persistente F3.1');
    await doctor.locator('[name=area_id]').selectOption(fixture.tickets.area_id);
    await doctor.locator('[name=location_kind]').selectOption('GENERAL');
    await doctor.locator('[name=location_description]').fill('Vestíbulo sintético');
    await inspect(doctor,'ticket-create'); await submit(doctor);
    await expect(doctor.getByRole('heading',{level:1})).toHaveText(/^CMC-\d{4}-\d+$/);
    const ticket = new URL(doctor.url()).pathname;
    const folio = await doctor.getByRole('heading',{level:1}).innerText();
    await doctor.goto(ticket+'actions/upload/');
    const source = JSON.parse(readFileSync(resolve('../../.cache/f2-active-demo.json'),'utf8'));
    // Only an already authorized synthetic fixture file is uploaded.
    await doctor.locator('input[type=file]').setInputFiles(resolve(source.directory,'synthetic-evidence.png'));
    await doctor.locator('[name=caption]').fill('Evidencia sintética de Preview'); await submit(doctor);
    await expect(doctor).toHaveURL(reference.origin+ticket); await inspect(doctor,'ticket-evidence');
    await login(staff,'staff'); await action(staff,ticket,'claim');
    await action(staff,ticket,'progress',{content:'Trabajo de mantenimiento sintético realizado'});
    await action(staff,ticket,'internal-note',{content:'Nota interna Preview restringida'});
    await inspect(staff,'staff-progress');
    await login(manager,'manager');
    for (let cycle=0;cycle<3;cycle++) {
      await action(manager,ticket,'resolve',{solution:`Solución sintética ciclo R${cycle}`});
      await doctor.goto(ticket); await expect(doctor.getByText('Nota interna Preview restringida',{exact:true})).toHaveCount(0);
      if (cycle<2) await action(doctor,ticket,'rebound',{reason:`Verificación sintética abre R${cycle+1}`});
    }
    await inspect(doctor,'ticket-r2'); await action(doctor,ticket,'accept',{comment:'Verificación sintética final satisfactoria'});
    await expect(doctor.getByText('Descripción original sintética persistente F3.1',{exact:true})).toBeVisible();
    await inspect(doctor,'ticket-closed');
    record('preview-created-ticket',{status:'PASS',ticket,folio,cycles:['R0','R1','R2'],closed:true,mutations:'UI only'});
  } finally { for (const context of contexts) await context.close(); }
});

test('F31-E2E-003 supervision uses descending priorities and scoped Excel', async ({page})=>{
  await login(page,'supervisor'); await page.goto('/portal/tickets/supervision/');
  await inspect(page,'supervision');
  const priorities = page.getByRole('heading',{name:'Prioridades actuales',exact:true}).locator('..');
  expect(await priorities.innerText()).toMatch(/Crítica[\s\S]*Alta[\s\S]*Normal[\s\S]*Baja/);
  await page.goto('/portal/tickets/export/?has_rebounds=yes'); await inspect(page,'ticket-export');
  const pending = page.waitForEvent('download'); await submit(page);
  const download=await pending; expect(download.suggestedFilename()).toMatch(/\.xlsx$/); expect(await download.failure()).toBeNull();
});

test('F31-E2E-004 full document prepare approve publish download acknowledge and repeat Excel', async ({browser})=>{
  const context=await browser.newContext(); const page=await context.newPage();
  try {
    await login(page,'manager'); await page.goto('/portal/documents/drafts/new/');
    const title='Documento integral Preview '+Date.now();
    await page.locator('[name=title]').fill(title); await page.locator('[name=description]').fill('Demostración sintética integral');
    await page.locator('[name=category]').selectOption(fixture.documents.categories.RULES);
    await page.locator('[name=track]').check(); await page.locator('[name=acknowledge]').check();
    await page.locator('input[name$="-institution"]').check(); await submit(page);
    await expect(page).toHaveURL(/\/drafts\/[0-9a-f-]+\/$/); const draft=new URL(page.url()).pathname;
    await page.goto(draft+'upload/');
    await page.locator('input[type=file]').setInputFiles(fixture.documents.asset_files.general);
    await submit(page); await expect(page).toHaveURL(reference.origin+draft); await page.goto(draft+'edit/');
    await page.locator('[name=file_ids]').first().check(); await submit(page); await expect(page).toHaveURL(reference.origin+draft);
    await inspect(page,'document-draft');
    await page.goto(draft+'actions/submit/'); await submit(page); await expect(page).toHaveURL(reference.origin+draft);
    await context.clearCookies(); await login(page,'supervisor'); await page.goto(draft+'actions/approve/');
    await inspect(page,'document-approval'); await submit(page); await expect(page).toHaveURL(reference.origin+draft);
    await context.clearCookies(); await login(page,'publisher'); await page.goto(draft+'actions/publish/'); await submit(page);
    await expect(page.getByText('Publicado',{exact:true})).toBeVisible();
    await page.goto('/portal/documents/?q='+encodeURIComponent(title));
    await page.getByRole('link',{name:title,exact:true}).click();
    const version=new URL(page.url()).pathname;
    await inspect(page,'document-published');
    await context.clearCookies(); await login(page,'owner'); await page.goto(version);
    const pending=page.waitForEvent('download'); await page.getByRole('button',{name:/^Descargar /}).first().click();
    expect(await (await pending).failure()).toBeNull();
    await page.goto(version+'acknowledge/'); await inspect(page,'document-acknowledgement');
    await page.locator('[name=confirmed]').check(); await submit(page);
    await expect(page.getByRole('heading',{name:'Lectura confirmada',exact:true})).toBeVisible();
    await context.clearCookies(); await login(page,'supervisor'); await page.goto(version+'metrics/'); await inspect(page,'document-metrics');
    await page.goto(version+'export/'); await page.locator('[name=confirm]').check();
    for(let i=0;i<2;i++) {
      const pending=page.waitForEvent('download'); await page.getByRole('button',{name:'Generar reporte Excel',exact:true}).click();
      expect(await (await pending).failure()).toBeNull();
      await expect(page.locator('[data-export-status]')).toHaveText('Reporte Excel generado correctamente.');
    }
    await inspect(page,'document-export-success'); record('preview-created-document',{status:'PASS',draft,version,title,mutations:'UI only'});
  } finally { await context.close(); }
});

test('F31-E2E-005 export feedback recovers from network, denial and overlapping submission',async({page})=>{
  await login(page,'supervisor'); const route='/portal/documents/reports/export/'; await page.goto(route);
  await page.locator('[name=confirm]').check(); const button=page.getByRole('button',{name:'Generar reporte Excel',exact:true});
  for(const failure of ['network','denied','truncated']) {
    await page.route('**/portal/documents/reports/export/',async request=>{
      if(request.request().method()!=='POST') return request.continue();
      if(failure==='network') return request.abort();
      return request.fulfill({status:failure==='denied'?403:200,contentType:failure==='denied'?'text/html':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',body:'invalid'});
    });
    await button.click(); await expect(page.locator('[data-export-status]')).toHaveAttribute('role','alert');
    await expect(button).toBeEnabled(); await expect(page.locator('[name=confirm]')).toBeChecked(); await page.unrouteAll({behavior:'wait'});
    const pending=page.waitForEvent('download'); await button.click(); expect(await (await pending).failure()).toBeNull();
    await expect(page.locator('[data-export-status]')).toHaveText('Reporte Excel generado correctamente.');
  }
  let posts=0; await page.route('**/portal/documents/reports/export/',async route=>{if(route.request().method()==='POST') { posts++; await new Promise(r=>setTimeout(r,250)); } await route.continue();});
  const pending=page.waitForEvent('download');
  await button.evaluate((node:HTMLButtonElement)=>{node.click();node.click();});
  expect(await (await pending).failure()).toBeNull(); expect(posts).toBe(1);
  await inspect(page,'export-feedback');
});

test('F31-E2E-006 effective profile navigation, technical denial and reflow',async({browser})=>{
  const matrix=[];
  for(const profile of ['owner','multiple','staff','cleaner','manager','committee','admin','reserve']) {
    const context=await browser.newContext(); const page=await context.newPage();
    try {
      await login(page,profile); await inspect(page,profile+'-profile');
      const links=await page.locator('main a').evaluateAll(nodes=>nodes.map(n=>new URL((n as HTMLAnchorElement).href).pathname));
      expect(new Set(links).size).toBe(links.length);
      const statuses=[];
      for(const route of ['/portal/documents/','/portal/tickets/','/portal/admin/users/','/api/v1/documents/']) statuses.push({route,status:(await page.goto(route))?.status()});
      if(['admin','reserve'].includes(profile)) expect(statuses.filter(x=>x.route.includes('documents')||x.route==='/portal/tickets/').every(x=>x.status===403)).toBeTruthy();
      matrix.push({profile,links,statuses});
      if(profile==='multiple') {
        await page.goto('/portal/'); await page.setViewportSize({width:320,height:740});
        expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy(); await inspect(page,'home-320');
        await page.evaluate(()=>document.documentElement.style.fontSize='200%');
        expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBeTruthy();
      }
    } finally { await context.close(); }
  }
  record('preview-profile-matrix',{status:'PASS',matrix});
});

test('F31-E2E-007 invitation links an existing person, retains ownership and inherits no reading',async({browser})=>{
  const adminContext=await browser.newContext(); const personContext=await browser.newContext();
  const admin=await adminContext.newPage(); const person=await personContext.newPage();
  const unique=Date.now().toString(); const email=`preview-${unique}@example.test`;
  const password='A9'+randomBytes(9).toString('hex');
  const legacy=JSON.parse(readFileSync(resolve('../../.cache/f3-active-demo.json'),'utf8'));
  const registry=JSON.parse(readFileSync(resolve(legacy.directory,'browser-registry-fixture.json'),'utf8')).registry;
  try {
    await login(admin,'admin2'); await admin.goto('/portal/registry/persons/new/');
    for(const [name,value] of Object.entries({reference:'PREVIEW-'+unique, first_name:'Persona',last_name:'Sintética Preview',email,primary_phone:'5550000000'})) await admin.locator(`[name=${name}]`).fill(value);
    await admin.locator('[name=is_owner]').check(); await submit(admin);
    await expect(admin).toHaveURL(/\/persons\/[0-9a-f-]+\/$/); const personRoute=new URL(admin.url()).pathname; const personId=personRoute.split('/').at(-2)!;
    await inspect(admin,'person-without-account');
    await admin.goto('/portal/registry/ownership/new/');
    await admin.locator('[name=reference]').fill('OWN-PREVIEW-'+unique);
    await admin.locator('[name=person_id]').selectOption(personId);
    await admin.locator('[name=office_id]').selectOption(registry.office_id);
    await admin.locator('[name=starts_at]').fill('2026-12-01T08:00');
    await admin.locator('[name=reason]').fill('Titularidad sintética previa a cuenta'); await submit(admin);
    await expect(admin).toHaveURL(/\/ownership\/[0-9a-f-]+\/$/); const ownership=new URL(admin.url()).pathname;
    await admin.goto(personRoute+'invite/'); await admin.locator('[name=roles][value=OWNER]').check(); await submit(admin);
    await expect(admin).toHaveURL(reference.origin+personRoute); await inspect(admin,'invited-person');
    const program = `import sys,json\nfrom pathlib import Path\nfrom cryptography.fernet import Fernet\nv=json.loads(sys.stdin.read()); cipher=Fernet(Path(v['key']).read_bytes().strip())\nfor p in sorted(Path(v['mail']).glob('*.enc'),key=lambda p:p.stat().st_mtime,reverse=True):\n d=json.loads(cipher.decrypt(p.read_bytes()))\n if d.get('kind')=='invitation' and d.get('recipient')==v['recipient']:\n  sys.stdout.write(d['link'].split('#token=',1)[1]); break\nelse: raise SystemExit('Captured synthetic invitation unavailable')`;
    // Captured pipe only: neither token nor key is included in evidence or console output.
    const token=execFileSync('podman',['exec','-i','astronexus-preview_backend_1','python','-c',program],{input:JSON.stringify({key:'/run/secrets/identity.key',mail:'/app/private/mail',recipient:email}),encoding:'utf8'}).trim();
    await person.goto('/portal/activate/'); await protectedInput(person,'token',token);
    await person.locator('[name=first_name]').fill('Persona'); await person.locator('[name=last_name]').fill('Sintética Preview');
    await person.locator('[name=primary_phone]').fill('5550000000'); await protectedInput(person,'password',password); await submit(person);
    await expect(person.getByRole('heading',{level:1})).toHaveText('Cuenta activada');
    await person.goto('/portal/login/'); await protectedInput(person,'email',email); await protectedInput(person,'password',password); await submit(person);
    await expect(person.getByRole('heading',{level:1})).toContainText('Bienvenido');
    await person.goto('/portal/registry/my-offices/'); await inspect(person,'invited-person-offices');
    await expect(person.locator(`a[href="/portal/registry/my-offices/${registry.office_id}/"]`)).toBeVisible();
    await person.goto('/portal/documents/pending/'); await inspect(person,'new-person-pending');
    await expect(person.locator('article')).not.toHaveCount(0);
    await person.locator('article h2 a').first().click(); await expect(person.getByRole('heading',{name:'Lectura confirmada',exact:true})).toHaveCount(0);
    await admin.goto(personRoute); await expect(admin.locator(`a[href="${ownership}"]`)).toBeVisible();
    writeFileSync(resolve(reference.directory,`journey-account-${unique}.json`),JSON.stringify({email,password,personRoute,ownership}),{flag:'wx',mode:0o600});
    record('preview-invitation',{status:'PASS',personRoute,ownership,existing_person_preserved:true,acknowledgement_inherited:false,mail:'local encrypted capture',mutations:'UI only'});
  } finally {await adminContext.close(); await personContext.close();}
});

test('F31-E2E-008 native export without JavaScript keeps CSRF protection',async({browser})=>{
  const context=await browser.newContext(); const page=await context.newPage();
  await login(page,'supervisor'); const state=await context.storageState(); await context.close();
  const native=await browser.newContext({javaScriptEnabled:false,storageState:state}); const view=await native.newPage();
  try {
    const response=await view.goto('/portal/documents/reports/export/?native=1');
    expect(response?.headers()['referrer-policy']).toBe('same-origin');
    await inspect(view,'export-native',false); await view.locator('[name=confirm]').check();
    const pending=view.waitForEvent('download'); await view.getByRole('button',{name:'Generar reporte Excel',exact:true}).click();
    expect(await (await pending).failure()).toBeNull();
    const denied=await view.request.post('/portal/documents/reports/export/?native=1',{form:{confirm:'on'}});
    expect(denied.status()).toBe(403);
  } finally { await native.close(); }
});

test('F31-E2E-009 multiple roles lose revoked export permission on the next interaction',async({browser})=>{
  const adminContext=await browser.newContext(); const memberContext=await browser.newContext();
  const admin=await adminContext.newPage(); const member=await memberContext.newPage();
  try {
    await login(admin,'admin3'); await admin.goto('/portal/admin/roles/');
    const option=admin.locator('[name=membership_id] option').filter({hasText:fixture.users.multiple.email});
    const membership=await option.getAttribute('value'); expect(membership).toBeTruthy();
    await admin.locator('[name=membership_id]').selectOption(membership!);
    await admin.locator('[name=role_code]').selectOption('DOCUMENT_SUPERVISOR');
    await admin.locator('[name=scope_type]').selectOption('institution');
    const assigned=admin.waitForResponse(response=>response.request().method()==='POST' && new URL(response.url()).pathname==='/portal/admin/roles/');
    await submit(admin); expect((await assigned).status()).toBe(302);
    await expect(admin.locator('tbody tr').first()).toContainText('Supervisión documental');
    await expect(admin.locator('.error-summary')).toHaveCount(0);
    const revoke=await admin.locator('tbody tr').first().getByRole('link',{name:'Revocar rol',exact:true}).getAttribute('href');
    expect(revoke).toBeTruthy();
    await login(member,'multiple'); await member.goto('/portal/documents/reports/export/');
    await expect(member.locator('[data-document-export]')).toBeVisible(); await member.locator('[name=confirm]').check();
    await inspect(member,'multiple-export-granted');
    await admin.goto(revoke!); await submit(admin); await expect(admin).toHaveURL(reference.origin+'/portal/admin/roles/');
    await member.getByRole('button',{name:'Generar reporte Excel',exact:true}).click();
    await expect(member.locator('[data-export-status]')).toHaveAttribute('role','alert');
    await login(member,'multiple'); await inspect(member,'multiple-after-revocation');
    expect((await member.goto('/portal/documents/reports/export/'))?.status()).toBe(403);
    expect((await member.goto('/portal/documents/'))?.status()).toBe(200);
    record('preview-revocation',{status:'PASS',profile:'multiple',granted:'DOCUMENT_SUPERVISOR',revoked:true,next_export:'denied',ordinary_document_access:'retained',mutations:'UI only'});
  } finally {await adminContext.close();await memberContext.close();}
});

test('F31-PERF-001 bounded browser timings for representative profiles',async({browser})=>{
  const samples=[];
  for(const profile of ['doctor','owner','supervisor','admin','admin2','admin3']) {
    const context=await browser.newContext(); const page=await context.newPage();
    try {
      const began=performance.now(); await login(page,profile);
      samples.push({profile,operation:fixture.users[profile].secret?'login-with-MFA':'login',milliseconds:performance.now()-began});
      for(let round=1;round<=3;round++) for(const path of (profile.startsWith('admin')?['/portal/']:['/portal/','/portal/tickets/','/portal/documents/','/portal/documents/?q=Reglamento'])) {
        const began=performance.now(); const response=await page.goto(path);
        samples.push({profile,operation:path,round,milliseconds:performance.now()-began,status:response?.status()});
        expect(response?.status()).toBe(200);
      }
      if(profile==='supervisor') {
        await page.goto('/portal/documents/reports/export/'); await page.locator('[name=confirm]').check();
        for(let round=1;round<=3;round++) {
          const began=performance.now(); const pending=page.waitForEvent('download');
          await page.getByRole('button',{name:'Generar reporte Excel',exact:true}).click();
          expect(await (await pending).failure()).toBeNull();
          samples.push({profile,operation:'document-export',round,milliseconds:performance.now()-began,status:200});
        }
      }
    } finally {await context.close();}
  }
  record('preview-browser-performance',{status:'PASS',samples,production_thresholds:'not defined',load:'one browser page at a time; synthetic data'});
});
