import { randomBytes } from 'node:crypto';
import { appendFileSync, constants, copyFileSync, readFileSync } from 'node:fs';

const example = new URL('../.env.example', import.meta.url);
const destination = new URL('../.env', import.meta.url);

try {
  copyFileSync(example, destination, constants.COPYFILE_EXCL);
  console.log('Created .env from .env.example for local development.');
} catch (error) {
  if (error.code !== 'EEXIST') {
    throw error;
  }
}

if (!process.env.MFA_ENCRYPTION_KEY && !/^MFA_ENCRYPTION_KEY=\S+/m.test(readFileSync(destination, 'utf8'))) {
  const key = randomBytes(32).toString('base64url') + '=';
  appendFileSync(destination, '\nMFA_ENCRYPTION_KEY=' + key + '\n');
}
