export class BadgeService {
  async getCounts() {
    return {
      feed: 0,
      chats: 0,
      alerts: 0,
      activity: 0,
    };
  }
}
