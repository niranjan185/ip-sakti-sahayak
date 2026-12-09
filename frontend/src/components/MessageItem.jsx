import React from 'react';
import { User, Landmark, Globe, Scale } from 'lucide-react';
import BilingualAnswerCard from './BilingualAnswerCard';

const JURISDICTION_CONFIG = {
  INDIA: {
    label: 'India (Domestic)',
    badgeClass: 'badge-jur-india',
    icon: Landmark,
  },
  INTERNATIONAL: {
    label: 'International Treaties',
    badgeClass: 'badge-jur-intl',
    icon: Globe,
  },
  COMPARATIVE: {
    label: 'Comparative (Dual)',
    badgeClass: 'badge-jur-comp',
    icon: Scale,
  },
};

export default function MessageItem({ message }) {
  if (message.sender === 'user') {
    const jurConfig = JURISDICTION_CONFIG[message.jurisdiction] || JURISDICTION_CONFIG.INDIA;
    const JurIcon = jurConfig.icon;
    return (
      <div className="message-wrapper message-user">
        <div className="message-user-bubble">
          <div className="message-header-user">
            <div className="message-user-left">
              <User size={14} strokeWidth={2} className="user-icon" aria-hidden="true" />
              <span className="user-label">Inquiry</span>
            </div>
            <span className={`msg-user-jur-badge ${jurConfig.badgeClass}`}>
              <JurIcon size={12} strokeWidth={2} aria-hidden="true" />
              <span>{jurConfig.label}</span>
            </span>
          </div>
          <div className="message-content">{message.text}</div>
        </div>
      </div>
    );
  }

  const jurisdictionMode = message.data?.jurisdiction || message.jurisdiction || 'INDIA';

  return (
    <div className={`message-wrapper message-assistant ${message.data?.is_abstention ? 'is-abstention' : ''}`}>
      <BilingualAnswerCard
        data={message.data}
        jurisdictionMode={jurisdictionMode}
      />
    </div>
  );
}
