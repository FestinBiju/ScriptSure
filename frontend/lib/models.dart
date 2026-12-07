import 'dart:convert';
import 'dart:typed_data';

enum UploadStatus { queued, processing, complete, error }

class UploadDocument {
  UploadDocument({required this.name, required this.bytes});
  final String name;
  final Uint8List bytes;
  UploadStatus status = UploadStatus.queued;
  MaskResult? result;
  String? error;
}

class PhiEntity {
  PhiEntity({required this.kind, required this.text});
  factory PhiEntity.fromJson(Map<String, dynamic> json) =>
      PhiEntity(kind: json['kind'] as String, text: json['text'] as String);
  final String kind;
  final String text;
  String get label => switch (kind) {
    'NAME' => 'Name',
    'GEOGRAPHIC' => 'Location',
    'DATE' => 'Date',
    'PHONE' => 'Phone',
    'SSN' => 'SSN',
    'IDENTIFIER' => 'Patient ID',
    _ => kind,
  };
}

class MaskResult {
  MaskResult({
    required this.image,
    required this.text,
    required this.maskedText,
    required this.entities,
    required this.warnings,
    required this.milliseconds,
    required this.width,
    required this.height,
    this.handwritingReviews = const [],
    this.reviewAreas = const [],
  });
  factory MaskResult.fromJson(Map<String, dynamic> json) => MaskResult(
    image: base64Decode(json['masked_image_base64'] as String),
    text: json['extracted_text'] as String,
    maskedText: json['masked_text'] as String,
    entities: (json['entities'] as List)
        .map((e) => PhiEntity.fromJson(e as Map<String, dynamic>))
        .toList(),
    warnings: (json['warnings'] as List).cast<String>(),
    milliseconds: json['processing_ms'] as int,
    width: json['width'] as int,
    height: json['height'] as int,
    handwritingReviews: (json['handwriting_reviews'] as List? ?? [])
        .map((e) => HandwritingReview.fromJson(e as Map<String, dynamic>))
        .toList(),
    reviewAreas: (json['review_regions'] as List? ?? [])
        .map((e) => ReviewArea.fromJson(e as Map<String, dynamic>))
        .toList(),
  );
  Uint8List image;
  final String text;
  final String maskedText;
  final List<PhiEntity> entities;
  final List<String> warnings;
  final int milliseconds;
  final int width;
  final int height;
  final List<HandwritingReview> handwritingReviews;
  final List<ReviewArea> reviewAreas;
  int manualMasks = 0;
}

class ReviewArea {
  ReviewArea({required this.id, required this.box, required this.reason});
  factory ReviewArea.fromJson(Map<String, dynamic> json) => ReviewArea(
    id: json['region_id'] as String,
    box: (json['box'] as List).map((value) => (value as num).toInt()).toList(),
    reason: json['reason'] as String,
  );
  final String id;
  final List<int> box;
  final String reason;
}

class HandwritingReview {
  HandwritingReview({
    required this.kind,
    required this.original,
    required this.reading,
    required this.alternatives,
    required this.applied,
    required this.reason,
  });
  factory HandwritingReview.fromJson(Map<String, dynamic> json) =>
      HandwritingReview(
        kind: json['kind'] as String,
        original: json['original'] as String,
        reading: json['reading'] as String,
        alternatives: (json['alternatives'] as List).cast<String>(),
        applied: json['applied'] as bool,
        reason: json['reason'] as String,
      );
  final String kind;
  final String original;
  final String reading;
  final List<String> alternatives;
  final bool applied;
  final String reason;
}
