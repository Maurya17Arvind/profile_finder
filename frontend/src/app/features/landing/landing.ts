import { CurrencyPipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { MatButtonModule } from '@angular/material/button';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatExpansionModule } from '@angular/material/expansion';
import { RouterLink } from '@angular/router';
import {
  LucideArrowRight,
  LucideBadgeCheck,
  LucideBan,
  LucideCheck,
  LucideDynamicIcon,
  LucideFileText,
  LucideMenu,
  LucideNetwork,
  LucidePlug,
  LucideShieldCheck,
  LucideSparkles,
  LucideTrash,
  LucideX,
} from '@lucide/angular';
import { catchError, of } from 'rxjs';

import { AuthService } from '../../core/auth/auth.service';
import { PLATFORMS } from '../../core/models/platforms';
import { PublicApiService } from '../../core/services/public-api.service';
import { Logo } from '../../shared/components/logo';

@Component({
  selector: 'app-landing',
  imports: [
    CurrencyPipe,
    Logo,
    MatButtonModule,
    MatButtonToggleModule,
    MatExpansionModule,
    RouterLink,
    LucideArrowRight,
    LucideBan,
    LucideCheck,
    LucideDynamicIcon,
    LucideMenu,
    LucideShieldCheck,
    LucideSparkles,
    LucideTrash,
    LucideX,
  ],
  templateUrl: './landing.html',
})
export class Landing {
  protected readonly auth = inject(AuthService);
  protected readonly platforms = PLATFORMS;
  protected readonly mobileNavOpen = signal(false);
  protected readonly currency = signal<'INR' | 'USD'>('INR');
  protected readonly year = new Date().getFullYear();

  private readonly plansResult = toSignal(
    inject(PublicApiService)
      .plans()
      .pipe(catchError(() => of(null))),
  );
  protected readonly plansLoading = computed(() => this.plansResult() === undefined);
  protected readonly plansError = computed(() => this.plansResult() === null);
  protected readonly plans = computed(() => this.plansResult() ?? []);

  /** Static illustration for the hero card — clearly labelled as not real data. */
  protected readonly previewRows = [
    { p: PLATFORMS[0], user: '@your-channel', status: 'VERIFIED', tone: 'bg-emerald-50 text-emerald-700' },
    { p: PLATFORMS[1], user: 'your-name', status: 'STRONG CROSS-LINK', tone: 'bg-brand-50 text-brand-700' },
    { p: PLATFORMS[7], user: 'u/yourname', status: 'UNCONFIRMED', tone: 'bg-amber-50 text-amber-700' },
    { p: PLATFORMS[2], user: '—', status: 'UNAVAILABLE', tone: 'bg-slate-100 text-slate-600' },
  ];

  protected readonly steps = [
    { title: 'Create your account', body: 'Register and verify your e-mail address.' },
    { title: 'Give explicit consent', body: 'Choose the platforms in scope. Consent is time-limited and revocable at any time.' },
    { title: 'Share what you know', body: 'Your name, usernames and website — plus optional OAuth connections to accounts you own.' },
    { title: 'Review the evidence', body: 'Every result shows its source and evidence category. You confirm or reject each one.' },
  ];

  protected readonly features = [
    { icon: LucideShieldCheck, title: 'Consent first', body: 'Jobs only run under an active, scoped consent. Revoke it and outstanding work stops immediately.' },
    { icon: LucidePlug, title: 'Official APIs only', body: 'OAuth connections and platform-approved APIs. Unavailable integrations are shown as unavailable — never guessed.' },
    { icon: LucideNetwork, title: 'Cross-link evidence', body: 'Accounts are linked through verified connections and reciprocal links from your own website or profiles.' },
    { icon: LucideBadgeCheck, title: 'Clear evidence categories', body: 'Verified, strong cross-link, user-confirmed, unconfirmed or unavailable. No opaque confidence scores.' },
    { icon: LucideFileText, title: 'PDF reports', body: 'Download an organised report of your confirmed profiles with sources and evidence.' },
    { icon: LucideTrash, title: 'Delete anytime', body: 'Delete individual jobs, all discovery data, or your whole account in a couple of clicks.' },
  ];

  protected readonly faqs = [
    {
      q: 'Can I search for someone else?',
      a: 'Only with their explicit authorisation. You must record how they authorised the search, and every job is tied to that consent record.',
    },
    {
      q: 'Do you use facial recognition?',
      a: 'No. We never use facial recognition, face embeddings, reverse image search or any biometric matching. An optional photo is only checked as a valid upload and deleted automatically.',
    },
    {
      q: 'Why is a platform marked as unavailable?',
      a: 'Several platforms require app review, partner approval or a paid API tier before profiles can be looked up. Until that approval exists we show the integration as unavailable instead of scraping or guessing.',
    },
    {
      q: 'How do you decide an account is mine?',
      a: 'Only through evidence: an OAuth connection you completed, a direct link from your verified accounts or website, or your own confirmation. Similar names or photos are never treated as proof.',
    },
    {
      q: 'What happens when I revoke consent?',
      a: 'Queued and running jobs are cancelled straight away and, if you choose, all data gathered under that consent is deleted.',
    },
  ];

  protected price(minor: number | undefined): number {
    return (minor ?? 0) / 100;
  }
}
