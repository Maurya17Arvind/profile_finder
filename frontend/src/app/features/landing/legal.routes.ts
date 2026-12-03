import { Component, input } from '@angular/core';
import { Routes } from '@angular/router';

import { Logo } from '../../shared/components/logo';

interface LegalSection {
  heading: string;
  body: string;
}

interface LegalDoc {
  title: string;
  updated: string;
  sections: LegalSection[];
}

const DOCS: Record<string, LegalDoc> = {
  terms: {
    title: 'Terms of Service',
    updated: '1 December 2026',
    sections: [
      { heading: 'The service', body: 'ProfileFinder AI helps you discover and organise public social media profiles that belong to you, or to a person who has explicitly authorised you, using official platform APIs, OAuth connections you complete and links that are already public.' },
      { heading: 'Your responsibilities', body: 'You may only run discovery for yourself or for someone who has explicitly authorised you, and you must record that authorisation. You must not use the service to stalk, harass, profile, discriminate against or surveil any person.' },
      { heading: 'Platform rules', body: 'Integrations are subject to each platform\'s developer terms. Where a platform has not approved access, the integration is shown as unavailable and no data is collected from it.' },
      { heading: 'Results', body: 'Results are evidence-based suggestions, not guarantees of identity. You are asked to confirm or reject each result.' },
      { heading: 'Termination', body: 'We may suspend accounts that breach these terms or the Acceptable Use Policy. You can delete your account at any time from Settings.' },
    ],
  },
  privacy: {
    title: 'Privacy Policy',
    updated: '1 December 2026',
    sections: [
      { heading: 'What we collect', body: 'Account data (name, e-mail, hashed password), consent records, identifiers you provide for discovery (name, usernames, website), OAuth connections you choose to make, and the public profile information returned by approved APIs.' },
      { heading: 'Photographs', body: 'An optional photograph is used only for upload validation and non-identifying visual checks. We never perform facial recognition, create face embeddings or run reverse image searches. Photos are encrypted and deleted automatically.' },
      { heading: 'Legal basis', body: 'We process personal data on the basis of your explicit consent, which is specific, time-limited and recorded with its policy version. You can withdraw it at any time.' },
      { heading: 'Your rights', body: 'You can view your consent records, withdraw consent, disconnect accounts, delete discovery jobs, and request deletion of all personal data or your account from Settings → Privacy. These rights reflect India\'s Digital Personal Data Protection Act, 2023.' },
      { heading: 'Security', body: 'Data is isolated per account at the database level, OAuth tokens are encrypted, passwords are hashed with Argon2id, and administrators cannot access your credentials or photographs.' },
      { heading: 'Retention', body: 'Discovery data is kept until you delete it. Photos are temporary. Consent records are retained as proof of lawful processing, with personal fields redacted when you delete your account.' },
    ],
  },
  'acceptable-use': {
    title: 'Acceptable Use Policy',
    updated: '1 December 2026',
    sections: [
      { heading: 'Allowed', body: 'Discovering and organising your own profiles; doing so for a client, family member or employee who has explicitly authorised you.' },
      { heading: 'Not allowed', body: 'Searching for people without their authorisation; attempting to identify people from photographs; harassment, doxxing or surveillance; bypassing platform restrictions; reselling results.' },
      { heading: 'Reporting abuse', body: 'Report suspected misuse to abuse@profilefinder.ai. Reports are reviewed by our trust & safety team and may lead to account suspension.' },
    ],
  },
};

@Component({
  selector: 'app-legal-page',
  imports: [Logo],
  template: `
    <header class="border-b border-slate-200 bg-white">
      <div class="mx-auto flex h-16 max-w-3xl items-center px-4 sm:px-6"><app-logo /></div>
    </header>
    @let d = doc();
    <main class="mx-auto max-w-3xl px-4 py-12 sm:px-6">
      <h1 class="text-3xl font-bold tracking-tight text-slate-900">{{ d.title }}</h1>
      <p class="mt-2 text-sm text-slate-500">Last updated {{ d.updated }}</p>
      @for (s of d.sections; track s.heading) {
        <section class="mt-8">
          <h2 class="text-lg font-semibold text-slate-900">{{ s.heading }}</h2>
          <p class="mt-2 leading-7 text-slate-700">{{ s.body }}</p>
        </section>
      }
    </main>
  `,
})
export class LegalPage {
  readonly slug = input.required<string>();
  protected doc(): LegalDoc {
    return DOCS[this.slug()] ?? DOCS['terms'];
  }
}

export const LEGAL_ROUTES: Routes = [
  { path: 'terms', component: LegalPage, data: { slug: 'terms' }, title: 'Terms of Service · ProfileFinder AI' },
  { path: 'privacy', component: LegalPage, data: { slug: 'privacy' }, title: 'Privacy Policy · ProfileFinder AI' },
  {
    path: 'acceptable-use',
    component: LegalPage,
    data: { slug: 'acceptable-use' },
    title: 'Acceptable Use · ProfileFinder AI',
  },
];
