package com.trader.ia

import android.os.Bundle
import android.widget.Button
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import com.google.firebase.firestore.FirebaseFirestore

class MainActivity : AppCompatActivity() {

    private val db = FirebaseFirestore.getInstance()
    private var winEnabled = true
    private var wdoEnabled = true
    private var bitEnabled = true

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        val txtLucro = findViewById<TextView>(R.id.txtLucro)
        val btnWIN = findViewById<Button>(R.id.btnToggleWIN)
        val btnWDO = findViewById<Button>(R.id.btnToggleWDO)
        val btnBIT = findViewById<Button>(R.id.btnToggleBIT)

        // 1. ESCUTAR STATUS DO ROBÔ (Lucro em Tempo Real)
        db.collection("bot_status").document("atual")
            .addSnapshotListener { snapshot, e ->
                if (snapshot != null && snapshot.exists()) {
                    val lucro = snapshot.get("lucro_dia") ?: 0.0
                    txtLucro.text = "R$ $lucro"
                }
            }

        // 2. COMANDOS DOS BOTÕES
        btnWIN.setOnClickListener {
            winEnabled = !winEnabled
            atualizarComandoRemoto()
        }

        btnWDO.setOnClickListener {
            wdoEnabled = !wdoEnabled
            atualizarComandoRemoto()
        }

        btnBIT.setOnClickListener {
            bitEnabled = !bitEnabled
            atualizarComandoRemoto()
        }
    }

    private fun atualizarComandoRemoto() {
        val ativos = mapOf(
            "WIN" to mapOf("habilitado" to winEnabled, "tipo" to "AUTO_WIN"),
            "WDO" to mapOf("habilitado" to wdoEnabled, "tipo" to "AUTO_WDO"),
            "BIT" to mapOf("habilitado" to bitEnabled, "tipo" to "AUTO_BIT")
        )

        val data = mapOf("ativos" to ativos)
        
        // Envia para a coleção que a ponte Python está escutando
        db.collection("bot_control").document("comandos").set(data)
    }
}
