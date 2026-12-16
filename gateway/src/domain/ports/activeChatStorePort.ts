export interface ActiveChatStorePort {
  isActive(chatId: string): Promise<boolean>;
  markActive(chatId: string): Promise<void>;
  markClosed(chatId: string): Promise<void>;
}

export class InMemoryActiveChatStore implements ActiveChatStorePort {
  private readonly active = new Set<string>();

  async isActive(chatId: string): Promise<boolean> {
    return this.active.has(chatId);
  }

  async markActive(chatId: string): Promise<void> {
    this.active.add(chatId);
  }

  async markClosed(chatId: string): Promise<void> {
    this.active.delete(chatId);
  }
}
