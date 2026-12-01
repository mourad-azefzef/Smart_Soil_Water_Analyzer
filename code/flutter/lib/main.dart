// Smart Soil & Water Analyzer - application mobile, version 4 (thème anime)
// A placer dans lib/main.dart. Dépendance : http (flutter pub add http)

import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;

// Adresse du Raspberry Pi sur le point d'accès du PC.
const String serveur = 'http://192.168.137.135:8001';

// Palette anime
const Color _rose = Color(0xFFFF6FAE);
const Color _violet = Color(0xFF8E7CFF);
const Color _menthe = Color(0xFF3CC9A0);
const Color _fond = Color(0xFFFFF4FA);
const Color _encre = Color(0xFF3D2B56);
const Color _bordure = Color(0xFFFFD1E8);

const List<String> nomsMois = [
  'Janvier', 'Février', 'Mars', 'Avril', 'Mai', 'Juin',
  'Juillet', 'Août', 'Septembre', 'Octobre', 'Novembre', 'Décembre',
];
const Map<String, String> niveaux = {
  'faible': 'Faible',
  'moyen': 'Moyen',
  'eleve': 'Élevé',
};

void main() => runApp(const SmartSoilApp());

class SmartSoilApp extends StatelessWidget {
  const SmartSoilApp({super.key});

  @override
  Widget build(BuildContext context) {
    final schema = ColorScheme.fromSeed(seedColor: _rose, brightness: Brightness.light)
        .copyWith(primary: _rose, secondary: _violet, tertiary: _menthe, surface: Colors.white);

    return MaterialApp(
      title: 'Smart Soil & Water',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: schema,
        useMaterial3: true,
        scaffoldBackgroundColor: _fond,
        inputDecorationTheme: InputDecorationTheme(
          filled: true,
          fillColor: Colors.white,
          border: OutlineInputBorder(
            borderRadius: BorderRadius.circular(16),
            borderSide: const BorderSide(color: _bordure, width: 2),
          ),
          focusedBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(16),
            borderSide: const BorderSide(color: _violet, width: 2),
          ),
        ),
        filledButtonTheme: FilledButtonThemeData(
          style: FilledButton.styleFrom(
            backgroundColor: _rose,
            foregroundColor: Colors.white,
            padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
          ),
        ),
      ),
      home: const Accueil(),
    );
  }
}

// En-tête en dégradé, commun à l'accueil et à l'historique.
PreferredSizeWidget _entete(String titre, {List<Widget>? actions, PreferredSizeWidget? bas}) {
  return AppBar(
    title: Text(titre,
        style: const TextStyle(fontWeight: FontWeight.w800, color: Colors.white)),
    centerTitle: true,
    foregroundColor: Colors.white,
    iconTheme: const IconThemeData(color: Colors.white),
    actionsIconTheme: const IconThemeData(color: Colors.white),
    actions: actions,
    bottom: bas,
    flexibleSpace: Container(
      decoration: const BoxDecoration(
        gradient: LinearGradient(
          colors: [_rose, _violet],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
      ),
    ),
  );
}

class Accueil extends StatefulWidget {
  const Accueil({super.key});

  @override
  State<Accueil> createState() => _AccueilState();
}

class _AccueilState extends State<Accueil> {
  final _formKey = GlobalKey<FormState>();
  final _phCtrl = TextEditingController();
  final _ecCtrl = TextEditingController();
  final _noteCtrl = TextEditingController();

  Map<String, dynamic>? _sol;
  Map<String, dynamic>? _eau;
  Map<String, dynamic>? _profil;
  Map<String, dynamic>? _analyse;
  String _n = 'moyen';
  String _p = 'moyen';
  String _k = 'moyen';
  int _mois = DateTime.now().month;
  bool _toutAfficher = false;
  String? _erreur;
  bool _occupe = false;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _charger();
    _timer = Timer.periodic(const Duration(seconds: 5), (_) => _charger());
  }

  @override
  void dispose() {
    _timer?.cancel();
    _phCtrl.dispose();
    _ecCtrl.dispose();
    _noteCtrl.dispose();
    super.dispose();
  }

  double? _nombre(String? texte) {
    if (texte == null) return null;
    return double.tryParse(texte.trim().replaceAll(',', '.'));
  }

  void _message(String texte) {
    if (!mounted) return;
    ScaffoldMessenger.of(context)
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(texte)));
  }

  // Envoi générique : renvoie null si le serveur est injoignable.
  Future<http.Response?> _post(String chemin, [Map<String, dynamic>? corps]) async {
    try {
      return await http
          .post(
            Uri.parse('$serveur$chemin'),
            headers: {'Content-Type': 'application/json'},
            body: corps == null ? null : jsonEncode(corps),
          )
          .timeout(const Duration(seconds: 30));
    } catch (_) {
      _message('Serveur injoignable');
      return null;
    }
  }

  Future<void> _charger() async {
    try {
      final r = await http
          .get(Uri.parse('$serveur/api/measurements/latest'))
          .timeout(const Duration(seconds: 4));
      if (!mounted) return;
      if (r.statusCode == 200) {
        final d = jsonDecode(utf8.decode(r.bodyBytes)) as Map<String, dynamic>;
        setState(() {
          _sol = d['soil'] as Map<String, dynamic>?;
          _eau = d['water'] as Map<String, dynamic>?;
          _profil = d['profile'] as Map<String, dynamic>?;
          _erreur = null;
        });
      } else {
        setState(() => _erreur = 'Erreur du serveur (${r.statusCode})');
      }
    } catch (_) {
      if (!mounted) return;
      setState(() => _erreur =
          'Serveur injoignable. Vérifiez le point d\'accès et le Raspberry Pi.');
    }
  }

  Future<void> _envoyerEau() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() => _occupe = true);
    final corps = <String, dynamic>{
      'water_ph': _nombre(_phCtrl.text),
      'water_ec_us_cm': _nombre(_ecCtrl.text),
    };
    final note = _noteCtrl.text.trim();
    if (note.isNotEmpty) corps['note'] = note;
    final r = await _post('/api/measurements/water', corps);
    if (r != null) {
      if (r.statusCode == 200) {
        _message('Mesure d\'eau enregistrée 💧');
        _phCtrl.clear();
        _ecCtrl.clear();
        _noteCtrl.clear();
        await _charger();
      } else {
        _message('Valeur refusée par le serveur (${r.statusCode})');
      }
    }
    if (mounted) setState(() => _occupe = false);
  }

  Future<void> _envoyerProfil() async {
    setState(() => _occupe = true);
    final r = await _post('/api/soil/profile',
        {'n_level': _n, 'p_level': _p, 'k_level': _k});
    if (r != null) {
      if (r.statusCode == 200) {
        _message('Profil N-P-K enregistré ✨');
        await _charger();
      } else {
        _message('Profil refusé par le serveur (${r.statusCode})');
      }
    }
    if (mounted) setState(() => _occupe = false);
  }

  Future<void> _analyser() async {
    setState(() => _occupe = true);
    final r = await _post('/api/analysis?month=$_mois');
    if (r != null && mounted) {
      if (r.statusCode == 200) {
        final d = jsonDecode(utf8.decode(r.bodyBytes)) as Map<String, dynamic>;
        setState(() => _analyse = d);
      } else if (r.statusCode == 404) {
        _message('Il faut au moins une mesure du sol et une mesure de l\'eau');
      } else {
        _message('Erreur du serveur (${r.statusCode})');
      }
    }
    if (mounted) setState(() => _occupe = false);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: _entete(
        '🌸 Smart Soil & Water 🌱',
        actions: [
          IconButton(
            onPressed: () => Navigator.push(
              context,
              MaterialPageRoute(builder: (_) => const Historique()),
            ),
            icon: const Icon(Icons.history),
            tooltip: 'Historique',
          ),
          IconButton(
            onPressed: _charger,
            icon: const Icon(Icons.refresh),
            tooltip: 'Actualiser',
          ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (_erreur != null)
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: const Color(0xFFFFE1EC),
                borderRadius: BorderRadius.circular(16),
              ),
              child: Text(_erreur!, style: const TextStyle(color: _encre)),
            ),
          if (_erreur != null) const SizedBox(height: 12),
          _carteMesures(),
          const SizedBox(height: 14),
          _carteSaisieEau(),
          const SizedBox(height: 14),
          _carteProfil(),
          const SizedBox(height: 14),
          _carteLancement(),
          const SizedBox(height: 14),
          if (_analyse != null) _carteAnalyse(),
        ],
      ),
    );
  }

  Widget _carte(List<Widget> enfants) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(18),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(24),
        border: Border.all(color: _bordure, width: 2),
        boxShadow: const [
          BoxShadow(color: Color(0x33FF6FAE), blurRadius: 16, offset: Offset(0, 6)),
        ],
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: enfants,
      ),
    );
  }

  Widget _titre(String texte) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Text(
        texte,
        style: Theme.of(context).textTheme.titleMedium?.copyWith(
              fontWeight: FontWeight.w800,
              color: _violet,
            ),
      ),
    );
  }

  Widget _ligne(String nom, String valeur, {String? detail}) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(nom, style: const TextStyle(color: _encre, fontWeight: FontWeight.w600)),
                if (detail != null)
                  Text(detail,
                      style: Theme.of(context).textTheme.bodySmall?.copyWith(color: _violet)),
              ],
            ),
          ),
          Text(valeur,
              style: const TextStyle(
                  fontSize: 18, fontWeight: FontWeight.w800, color: _rose)),
        ],
      ),
    );
  }

  Widget _carteMesures() {
    final sol = _sol;
    final eau = _eau;
    final p = _profil;
    return _carte([
      _titre('🌱 Dernières mesures'),
      _ligne('pH du sol', sol == null ? '-' : '${sol['soil_ph']}',
          detail: 'Encodeur rotatif (ESP32)'),
      _ligne('EC du sol', sol == null ? '-' : '${sol['soil_ec_ds_m']} dS/m',
          detail: 'Potentiomètre (ESP32)'),
      _ligne('Salinité', sol == null ? '-' : '${sol['salinite'] ?? '-'}',
          detail: 'Règle de base (Python)'),
      if (sol != null)
        Padding(
          padding: const EdgeInsets.only(top: 4),
          child: Text('Reçu le ${'${sol['timestamp']}'.replaceFirst('T', ' à ')}',
              style: Theme.of(context).textTheme.bodySmall),
        ),
      if (p != null)
        _ligne('Profil N / P / K',
            '${p['n_label']} / ${p['p_label']} / ${p['k_label']}',
            detail: 'Saisi dans l\'application'),
      const Divider(height: 28, color: _bordure, thickness: 2),
      _ligne('pH de l\'eau', eau == null ? '-' : '${eau['water_ph']}',
          detail: 'Saisie manuelle'),
      _ligne('EC de l\'eau', eau == null ? '-' : '${eau['water_ec_us_cm']} µS/cm',
          detail: 'Saisie manuelle'),
    ]);
  }

  Widget _carteSaisieEau() {
    const clavier = TextInputType.numberWithOptions(decimal: true);
    return _carte([
      Form(
        key: _formKey,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            _titre('💧 Mesure de l\'eau'),
            TextFormField(
              controller: _phCtrl,
              keyboardType: clavier,
              decoration: const InputDecoration(
                labelText: 'pH de l\'eau (0 à 14)',
              ),
              validator: (v) {
                final n = _nombre(v);
                if (v == null || v.trim().isEmpty) return 'Obligatoire';
                if (n == null) return 'Nombre invalide';
                if (n < 0 || n > 14) return 'Le pH doit être entre 0 et 14';
                return null;
              },
            ),
            const SizedBox(height: 12),
            TextFormField(
              controller: _ecCtrl,
              keyboardType: clavier,
              decoration: const InputDecoration(
                labelText: 'EC de l\'eau (µS/cm)',
              ),
              validator: (v) {
                final n = _nombre(v);
                if (v == null || v.trim().isEmpty) return 'Obligatoire';
                if (n == null) return 'Nombre invalide';
                if (n < 0) return 'L\'EC doit être positive';
                return null;
              },
            ),
            const SizedBox(height: 12),
            TextFormField(
              controller: _noteCtrl,
              decoration: const InputDecoration(
                labelText: 'Note (facultatif)',
              ),
            ),
            const SizedBox(height: 14),
            Align(
              alignment: Alignment.centerRight,
              child: FilledButton.tonal(
                onPressed: _occupe ? null : _envoyerEau,
                child: const Text('Enregistrer l\'eau'),
              ),
            ),
          ],
        ),
      ),
    ]);
  }

  Widget _choixNiveau(String nom, String valeur, ValueChanged<String> onChange) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(nom, style: const TextStyle(color: _encre, fontWeight: FontWeight.w600)),
          const SizedBox(height: 6),
          SizedBox(
            width: double.infinity,
            child: SegmentedButton<String>(
              showSelectedIcon: false,
              style: SegmentedButton.styleFrom(
                selectedBackgroundColor: _menthe,
                selectedForegroundColor: Colors.white,
              ),
              segments: [
                for (final e in niveaux.entries)
                  ButtonSegment<String>(value: e.key, label: Text(e.value)),
              ],
              selected: {valeur},
              onSelectionChanged: (s) => onChange(s.first),
            ),
          ),
        ],
      ),
    );
  }

  Widget _carteProfil() {
    return _carte([
      _titre('🧬 Profil N-P-K'),
      Text(
        'Niveaux du sol saisis par vous (test de sol ou étiquette). '
        'Sans profil, l\'analyse suppose un niveau moyen.',
        style: Theme.of(context).textTheme.bodySmall,
      ),
      const SizedBox(height: 12),
      _choixNiveau('Azote (N)', _n, (v) => setState(() => _n = v)),
      _choixNiveau('Phosphore (P)', _p, (v) => setState(() => _p = v)),
      _choixNiveau('Potassium (K)', _k, (v) => setState(() => _k = v)),
      const SizedBox(height: 4),
      Align(
        alignment: Alignment.centerRight,
        child: FilledButton.tonal(
          onPressed: _occupe ? null : _envoyerProfil,
          child: const Text('Enregistrer le profil'),
        ),
      ),
    ]);
  }

  Widget _carteLancement() {
    return _carte([
      _titre('🔮 Analyse'),
      DropdownMenu<int>(
        initialSelection: _mois,
        expandedInsets: EdgeInsets.zero,
        label: const Text('Mois de semis ou de plantation'),
        onSelected: (m) {
          if (m != null) setState(() => _mois = m);
        },
        dropdownMenuEntries: [
          for (var i = 1; i <= 12; i++)
            DropdownMenuEntry<int>(value: i, label: nomsMois[i - 1]),
        ],
      ),
      const SizedBox(height: 14),
      SizedBox(
        width: double.infinity,
        child: FilledButton.icon(
          onPressed: _occupe ? null : _analyser,
          icon: const Icon(Icons.auto_awesome),
          label: const Text('Analyser le sol et l\'eau'),
        ),
      ),
    ]);
  }

  Widget _culture(Map<String, dynamic> c) {
    final score = (c['score'] as num).toInt();
    final couleur = score >= 80
        ? _menthe
        : score >= 50
            ? const Color(0xFFFFA64D)
            : _rose;
    final petit = Theme.of(context).textTheme.bodySmall;
    final details = <dynamic>[
      ...(c['limits'] as List<dynamic>),
      ...(c['fertilisation'] as List<dynamic>),
    ];
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text('${c['crop']}',
                    style: const TextStyle(fontWeight: FontWeight.w700, color: _encre)),
              ),
              if (c['in_season'] != true) Text('hors période', style: petit),
              const SizedBox(width: 8),
              Text('$score %',
                  style: TextStyle(fontWeight: FontWeight.w800, color: couleur)),
            ],
          ),
          const SizedBox(height: 6),
          ClipRRect(
            borderRadius: BorderRadius.circular(8),
            child: LinearProgressIndicator(
              value: score / 100,
              minHeight: 8,
              color: couleur,
              backgroundColor: const Color(0xFFF3E8F5),
            ),
          ),
          for (final d in details) Text('• $d', style: petit),
        ],
      ),
    );
  }

  Widget _carteAnalyse() {
    final a = _analyse!;
    final sol = a['soil'] as Map<String, dynamic>? ?? {};
    final petit = Theme.of(context).textTheme.bodySmall;
    final classement = (a['ranking'] as List<dynamic>? ?? [])
        .cast<Map<String, dynamic>>();
    final visibles = _toutAfficher ? classement : classement.take(8).toList();
    final alertes = a['warnings'] as List<dynamic>? ?? [];

    return _carte([
      _titre('✨ Résultat de l\'analyse'),
      Text('${a['advice']}', style: const TextStyle(color: _encre)),
      const SizedBox(height: 10),
      Text(
        'EC du sol : ${sol['ec_ds_m'] ?? '-'} dS/m — salinité : ${sol['salinite'] ?? '-'}',
        style: petit,
      ),
      Text(
        'Profil N-P-K : ${sol['npk_origin'] ?? '-'} — '
        'N ${sol['n_level'] ?? '-'}, P ${sol['p_level'] ?? '-'}, K ${sol['k_level'] ?? '-'}',
        style: petit,
      ),
      const Divider(height: 28, color: _bordure, thickness: 2),
      Text('🌿 Classement des cultures',
          style: Theme.of(context).textTheme.labelLarge?.copyWith(color: _violet)),
      for (final c in visibles) _culture(c),
      if (classement.length > 8)
        TextButton(
          onPressed: () => setState(() => _toutAfficher = !_toutAfficher),
          child: Text(_toutAfficher
              ? 'Afficher moins'
              : 'Afficher les ${classement.length} cultures'),
        ),
      if (alertes.isNotEmpty) ...[
        const Divider(height: 28, color: _bordure, thickness: 2),
        for (final w in alertes)
          Padding(
            padding: const EdgeInsets.only(bottom: 6),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Icon(Icons.warning_amber_rounded, size: 18, color: _rose),
                const SizedBox(width: 6),
                Expanded(child: Text('$w', style: petit)),
              ],
            ),
          ),
      ],
      const SizedBox(height: 8),
      Text('Analyse du ${a['timestamp']}', style: petit),
    ]);
  }
}

class Historique extends StatefulWidget {
  const Historique({super.key});

  @override
  State<Historique> createState() => _HistoriqueState();
}

class _HistoriqueState extends State<Historique> {
  List<dynamic> _analyses = [];
  List<dynamic> _eau = [];
  List<dynamic> _sol = [];
  bool _chargement = true;
  String? _erreur;

  @override
  void initState() {
    super.initState();
    _charger();
  }

  Future<void> _charger() async {
    setState(() {
      _chargement = true;
      _erreur = null;
    });
    try {
      final a = await http
          .get(Uri.parse('$serveur/api/analysis/history?limit=20'))
          .timeout(const Duration(seconds: 10));
      final m = await http
          .get(Uri.parse('$serveur/api/measurements/history?limit=50'))
          .timeout(const Duration(seconds: 10));
      if (!mounted) return;
      final mesures =
          jsonDecode(utf8.decode(m.bodyBytes)) as Map<String, dynamic>;
      setState(() {
        _analyses = jsonDecode(utf8.decode(a.bodyBytes)) as List<dynamic>;
        _eau = mesures['water'] as List<dynamic>;
        _sol = mesures['soil'] as List<dynamic>;
        _chargement = false;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _erreur = 'Historique indisponible : serveur injoignable';
        _chargement = false;
      });
    }
  }

  String _date(dynamic t) => '${t ?? ''}'.replaceFirst('T', ' à ');

  Widget _liste(List<dynamic> elements, Widget Function(Map<String, dynamic>) ligne) {
    if (elements.isEmpty) {
      return const Center(child: Text('Aucune donnée ☁️'));
    }
    return ListView.builder(
      padding: const EdgeInsets.all(12),
      itemCount: elements.length,
      itemBuilder: (_, i) => ligne(elements[i] as Map<String, dynamic>),
    );
  }

  Widget _boite(Widget enfant) {
    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: _bordure, width: 2),
        boxShadow: const [
          BoxShadow(color: Color(0x22FF6FAE), blurRadius: 12, offset: Offset(0, 4)),
        ],
      ),
      child: enfant,
    );
  }

  Widget _ligneAnalyse(Map<String, dynamic> a) {
    final cultures = (a['combined_crops'] as List<dynamic>? ?? []).join(', ');
    return _boite(
      Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(_date(a['timestamp']),
              style: const TextStyle(fontWeight: FontWeight.w800, color: _violet)),
          const SizedBox(height: 6),
          Text('${a['advice'] ?? ''}', style: const TextStyle(color: _encre)),
          const SizedBox(height: 6),
          Text(
            cultures.isEmpty
                ? 'Aucune culture conseillée'
                : 'Conseillées : $cultures',
            style: Theme.of(context).textTheme.bodySmall?.copyWith(color: _menthe),
          ),
        ],
      ),
    );
  }

  Widget _ligneEau(Map<String, dynamic> e) {
    final note = e['note'];
    return _boite(
      Row(
        children: [
          const Icon(Icons.water_drop, color: _violet),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('pH ${e['water_ph']}  ·  EC ${e['water_ec_us_cm']} µS/cm',
                    style: const TextStyle(fontWeight: FontWeight.w700, color: _encre)),
                Text(note == null || '$note'.isEmpty
                    ? _date(e['timestamp'])
                    : '${_date(e['timestamp'])}\n$note'),
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _ligneSol(Map<String, dynamic> s) {
    return _boite(
      Row(
        children: [
          const Icon(Icons.grass, color: _menthe),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('pH ${s['soil_ph']}  ·  EC sol ${s['soil_ec_ds_m']} dS/m',
                    style: const TextStyle(fontWeight: FontWeight.w700, color: _encre)),
                Text('${_date(s['timestamp'])}\nSalinité : ${s['salinite'] ?? '-'}'),
              ],
            ),
          ),
        ],
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    Widget corps;
    if (_chargement) {
      corps = const Center(child: CircularProgressIndicator(color: _rose));
    } else if (_erreur != null) {
      corps = Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Text(_erreur!),
        ),
      );
    } else {
      corps = TabBarView(
        children: [
          _liste(_analyses, _ligneAnalyse),
          _liste(_eau, _ligneEau),
          _liste(_sol, _ligneSol),
        ],
      );
    }
    return DefaultTabController(
      length: 3,
      child: Scaffold(
        appBar: _entete(
          '📜 Historique',
          actions: [
            IconButton(
              onPressed: _charger,
              icon: const Icon(Icons.refresh),
              tooltip: 'Actualiser',
            ),
          ],
          bas: const TabBar(
            indicatorColor: Colors.white,
            labelColor: Colors.white,
            unselectedLabelColor: Color(0xCCFFFFFF),
            tabs: [
              Tab(text: 'Analyses'),
              Tab(text: 'Eau'),
              Tab(text: 'Sol'),
            ],
          ),
        ),
        body: corps,
      ),
    );
  }
}
