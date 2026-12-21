/// Data profil pengguna yang dikembalikan backend.
class UserProfile {
  const UserProfile({
    required this.id,
    required this.email,
    required this.timezone,
    required this.currency,
    required this.isActive,
    required this.createdAt,
    this.displayName,
  });

  final String id;
  final String email;
  final String? displayName;
  final String timezone;
  final String currency;
  final bool isActive;
  final DateTime createdAt;

  String get greetingName {
    final name = displayName?.trim();
    if (name != null && name.isNotEmpty) {
      return name;
    }
    return email.split('@').first;
  }

  factory UserProfile.fromJson(Map<String, dynamic> json) {
    return UserProfile(
      id: json['id'] as String,
      email: json['email'] as String,
      displayName: json['display_name'] as String?,
      timezone: (json['timezone'] as String?) ?? 'Asia/Jakarta',
      currency: (json['currency'] as String?) ?? 'IDR',
      isActive: (json['is_active'] as bool?) ?? true,
      createdAt: DateTime.parse(json['created_at'] as String),
    );
  }
}

/// Pasangan token autentikasi dari backend.
class TokenPair {
  const TokenPair({
    required this.accessToken,
    required this.refreshToken,
    required this.expiresIn,
  });

  final String accessToken;
  final String refreshToken;
  final int expiresIn;

  factory TokenPair.fromJson(Map<String, dynamic> json) {
    return TokenPair(
      accessToken: json['access_token'] as String,
      refreshToken: json['refresh_token'] as String,
      expiresIn: (json['expires_in'] as int?) ?? 1800,
    );
  }
}

/// Jawaban endpoint login dan register.
class AuthSession {
  const AuthSession({
    required this.user,
    required this.tokens,
  });

  final UserProfile user;
  final TokenPair tokens;

  factory AuthSession.fromJson(Map<String, dynamic> json) {
    return AuthSession(
      user: UserProfile.fromJson(json['user'] as Map<String, dynamic>),
      tokens: TokenPair.fromJson(json),
    );
  }
}
