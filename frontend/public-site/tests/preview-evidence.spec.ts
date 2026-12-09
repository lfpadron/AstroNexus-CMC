import { test, expect } from '@playwright/test';
import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import { inspect, login, record } from './preview-helpers';

test('F31-UI-001 representative access work queue export error and observed service status', async ({page})=>{
  await page.goto('/acceso/'); await inspect(page,'public-access');
  await login(page,'staff'); await page.goto('/portal/tickets/?scope=area');
  await expect(page.locator('main')).toBeVisible(); await inspect(page,'work-queue');
  await page.context().clearCookies(); await login(page,'supervisor');
  await page.goto('/portal/documents/'); await inspect(page,'document-catalog');
  await page.goto('/portal/documents/reports/export/'); await page.locator('[name=confirm]').check();
  await page.route('**/portal/documents/reports/export/', async route=> {
    if(route.request().method()==='POST') return route.abort();
    return route.continue();
  });
  await page.getByRole('button',{name:'Generar reporte Excel',exact:true}).click();
  await expect(page.locator('[data-export-status]')).toHaveAttribute('role','alert');
  await inspect(page,'export-error'); await page.unrouteAll({behavior:'wait'});
  const observed=JSON.parse(execFileSync(resolve('../../.venv/Scripts/python.exe'),['-c',
    'import json; from scripts.preview_state import reference; from scripts.preview_runtime import status; print(json.dumps(status(reference())))'],
    {cwd:resolve('../..'),encoding:'utf8'}));
  expect(observed.state).toBe('READY');
  await page.setContent('<!doctype html><html lang="es-MX"><head><title>Estado observado de Preview</title></head><body style="font-family:system-ui;color:#17363c;background:#f5f9f9;margin:32px"><main><h1>DEMO sintética · Estado de servicios</h1><p>Captura de evidencia operativa; no es una pantalla del producto.</p><pre style="white-space:pre-wrap"></pre></main></body></html>');
  await page.locator('pre').evaluate((node,value)=>node.textContent=JSON.stringify(value,null,2),observed);
  await inspect(page,'services-observed'); record('preview-service-observation',observed);
});

