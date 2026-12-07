import 'dart:async';
import 'dart:convert';
import 'package:http/http.dart' as http;
import 'models.dart';

class ApiException implements Exception {
  ApiException(this.message);
  final String message;
  @override
  String toString() => message;
}

class PhiApi {
  PhiApi({http.Client? client, String? baseUrl})
    : _client = client ?? http.Client(),
      baseUrl = baseUrl ?? const String.fromEnvironment('API_BASE_URL');
  final http.Client _client;
  final String baseUrl;

  Uri endpoint(String path) => baseUrl.isEmpty
      ? Uri.base.resolve(path)
      : Uri.parse('${baseUrl.replaceFirst(RegExp(r'/$'), '')}$path');

  Future<Map<String, dynamic>> health() async {
    final response = await _client
        .get(endpoint('/api/health'))
        .timeout(const Duration(seconds: 8));
    return jsonDecode(response.body) as Map<String, dynamic>;
  }

  Future<MaskResult> process(UploadDocument document) async {
    try {
      final request = http.MultipartRequest('POST', endpoint('/api/process'))
        ..files.add(
          http.MultipartFile.fromBytes(
            'files',
            document.bytes,
            filename: document.name,
          ),
        );
      final response = await (() async {
        final streamed = await _client.send(request);
        return http.Response.fromStream(streamed);
      })().timeout(const Duration(minutes: 6));
      final json = jsonDecode(response.body) as Map<String, dynamic>;
      if (response.statusCode != 200) {
        throw ApiException(
          json['detail'] is String
              ? json['detail'] as String
              : 'The backend could not process this image. Please retry.',
        );
      }
      final result = (json['documents'] as List).single as Map<String, dynamic>;
      if (result['status'] == 'error') {
        throw ApiException(result['error'] as String);
      }
      return MaskResult.fromJson(result);
    } on TimeoutException {
      throw ApiException(
        'Processing took too long. Try a smaller image or retry.',
      );
    } on http.ClientException {
      throw ApiException(
        'Cannot reach the backend. Check that it is running and retry.',
      );
    } on FormatException {
      throw ApiException(
        'The backend returned an unexpected response. Check its URL and retry.',
      );
    }
  }

  void close() => _client.close();
}
