import type { E2EConfig } from 'e2e';
import { web } from '@e2e-dev/web';

// Runs the app in demo mode, so the browser test is free and needs no API key.
export default {
  tests: 'tests/**/*.e2e.ts',
  targets: [
    {
      engine: web({ locale: 'pl-PL' }),
      app: {
        url: 'http://127.0.0.1:0',
        command: {
          executable: 'uv',
          args: ['run', '--project', '..', 'uvicorn', '--app-dir', '../src', '--factory',
            'rental_checker.web:from_environment', '--port', '{port}'],
          env: { RENTAL_CHECKER_AI: 'demo' },
          log: '.e2e/logs/app.log',
        },
      },
    },
  ],
} satisfies E2EConfig;
